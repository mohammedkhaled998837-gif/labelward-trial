"""Shared register helpers for the screens.

The decision/event/assignment registers share their row actions
and answer texts; the one copy of each lives here. Their CSV
shapes live in ``register_csv`` and their printable sheets in
``register_print`` and ``register_decision_print``, all re-exported
below so screens keep one import home.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from typing import TYPE_CHECKING, Protocol, cast

from ..import_common_fields import required_mapping
from ..store_common import Annotation
from .common import esc
from .register_csv import CORRECTION_CSV_FIELDS as CORRECTION_CSV_FIELDS
from .register_csv import DELIVERY_CSV_HEADER as DELIVERY_CSV_HEADER
from .register_csv import AssignmentCsvRow as AssignmentCsvRow
from .register_csv import DeliveryCsvRow as DeliveryCsvRow
from .register_csv import assignment_csv_row as assignment_csv_row
from .register_csv import correction_csv_cells as correction_csv_cells
from .register_csv import decision_csv as decision_csv
from .register_csv import decision_event_csv as decision_event_csv
from .register_csv import delivery_csv_row as delivery_csv_row
from .register_csv import detail_actor_csv as detail_actor_csv
from .register_csv import event_register_csv as event_register_csv
from .register_csv import undone_event_csv as undone_event_csv
from .register_csv import value_change_csv as value_change_csv
from .register_decision_print import QueueDecisionRowT as QueueDecisionRowT
from .register_decision_print import ValueChangeDecisionRowT as ValueChangeDecisionRowT
from .register_decision_print import (
    all_action_decision_print_page as all_action_decision_print_page,
)
from .register_decision_print import detail_event_print_page as detail_event_print_page
from .register_decision_print import (
    four_kind_decision_print_page as four_kind_decision_print_page,
)
from .register_decision_print import (
    queue_decision_print_page as queue_decision_print_page,
)
from .register_decision_print import (
    two_kind_decision_print_page as two_kind_decision_print_page,
)
from .register_decision_print import (
    value_change_decision_print_page as value_change_decision_print_page,
)
from .register_print import CorrectionDecisionRowT as CorrectionDecisionRowT
from .register_print import (
    all_batch_decision_print_page as all_batch_decision_print_page,
)
from .register_print import archived_banner as archived_banner
from .register_print import archived_print_note as archived_print_note
from .register_print import batch_event_print_page as batch_event_print_page
from .register_print import correction_decision_action as correction_decision_action
from .register_print import (
    correction_decision_print_page as correction_decision_print_page,
)
from .register_print import detail_actor_event_rows as detail_actor_event_rows
from .register_print import kind_decision_print_page as kind_decision_print_page
from .register_print import (
    kind_detail_actor_event_rows as kind_detail_actor_event_rows,
)
from .register_print import undone_event_rows as undone_event_rows

if TYPE_CHECKING:
    from ..store_admin_types import EventRow
    from ..store_batches_types import BatchRow


class BatchEventsStore(Protocol):
    """The store surface a batch event register reads."""

    def get_batch(self, batch_id: int) -> BatchRow | None: ...

    def list_events(self, batch_id: int, limit: int) -> list[EventRow]: ...

    def count_events(self, batch_id: int) -> int: ...


def batch_event_register(
    store: BatchEventsStore, batch_id: int, kinds: Collection[str]
) -> tuple[BatchRow, list[EventRow]] | None:
    """The batch and its recorded events of the given kinds,
    newest first; None when the batch does not exist."""
    batch = store.get_batch(batch_id)
    if not batch:
        return None
    total = store.count_events(batch_id)
    events = [
        event for event in store.list_events(batch_id, total) if event["kind"] in kinds
    ]
    return batch, events


def project_split_rows(
    split: Iterable[Mapping[str, object]], *, dir_auto: bool = False
) -> str:
    """The per-project split table rows, as the projects screen and
    the month projects sheet both print them."""
    rows = ""
    for r in split:
        per_label = required_mapping(r["per_label_final"], "per-label final counts")
        project_cell = (
            f'<td dir="auto">{esc(r["project"])}</td>'
            if dir_auto
            else f"<td>{esc(r['project'])}</td>"
        )
        rows += (
            f"<tr>{project_cell}"
            f"<td>{r['imported']}</td><td>{r['delivered']}</td>"
            f"<td>{r.get('ready', 0)}</td><td>{r['excluded']}</td>"
            f"<td>{r['unlabeled']}</td>"
            f"<td>{r['detection_delivered']}</td>"
            f"<td>{r['classification_finals']} (agreed "
            f"{r['finals_agreed']}, adjudicated "
            f"{r['finals_adjudicated']}, single "
            f"{r['finals_single']})</td>"
            "<td>"
            + esc(", ".join(f"{k} {v}" for k, v in sorted(per_label.items())) or "none")
            + "</td>"
            f"<td>{r['agreed_original']}/{r['compared_original']}"
            + (f" ({esc(r['agreement_note'])})" if r.get("agreement_note") else "")
            + "</td></tr>"
        )
    return rows


def submission_answer_texts(
    boxes_text: Callable[[Sequence[Annotation]], str],
    sub: Mapping[str, object] | None,
) -> tuple[str, str, str]:
    """An assignment's current answer, original answer, and answer
    history as text: the label, or the box set when there is none.
    No submission is three empty texts."""
    if not sub:
        return "", "", ""
    label = cast("str | None", sub.get("label"))
    annotations = cast("Sequence[Annotation]", sub.get("annotations") or [])
    original_label = cast("str | None", sub.get("original_label"))
    original_annotations = cast(
        "Sequence[Annotation]", sub.get("original_annotations") or []
    )
    history = cast("Iterable[Mapping[str, object]]", sub.get("history") or [])
    current = label or boxes_text(annotations)
    original = original_label or boxes_text(original_annotations)
    history_parts = []
    for h in history:
        annotations = cast("Sequence[Annotation]", h.get("annotations") or [])
        history_parts.append(
            f"{h.get('label') or boxes_text(annotations)} at {h.get('submitted_at')}"
        )
    history_text = "; ".join(history_parts)
    return current, original, history_text


def submission_answer_html(
    boxes_text: Callable[[Sequence[Annotation]], str],
    sub: Mapping[str, object] | None,
) -> str:
    """The answer line an assignment row shows on screen."""
    if not sub:
        return "no answer yet"
    current, original, history = submission_answer_texts(boxes_text, sub)
    return f"current: {esc(current)}; original: {esc(original)}" + (
        f"; history: {esc(history)}" if history else ""
    )


def register_row_actions(
    form: Callable[[str, str, str], str],
    base: str,
    withdrawn: object,
    correct_fields: str,
) -> tuple[str, str]:
    """A register row's actions and standing: restore when
    withdrawn, otherwise correct (with the register's own fields)
    and withdraw."""
    if withdrawn:
        return (
            register_reason_form(form, f"{base}/restore", "restore", "Restore"),
            "withdrawn",
        )
    return (
        register_reason_form(
            form, f"{base}/correct", "correct", "Correct", correct_fields
        )
        + register_reason_form(form, f"{base}/withdraw", "withdraw", "Withdraw"),
        "standing",
    )


def assignment_queue_fields(
    options: str,
    person_label: str,
    person_name: str,
    note_label: str,
    recorded: Mapping[str, object] | None = None,
) -> str:
    """The assignment fields a tracked queue register asks for:
    task, person, assigned date, note, state, and the done fields.
    A correction form carries the recorded text values so fixing
    one field never forces retyping the rest from memory; the
    task and state choices stay unpreselected, and a new-entry
    form (no recorded row) stays blank."""
    values = recorded or {}

    def value(name: str) -> str:
        return esc(str(values.get(name) or ""))

    return (
        f'<label>Task <select name="item_id" required>{options}</select></label> '
        f'<label>{person_label} <input name="{person_name}" '
        f'value="{value(person_name)}" required></label> '
        "<label>Assigned date (YYYY-MM-DD) "
        f'<input name="assigned_date" value="{value("assigned_date")}" '
        "required></label> "
        f'<label>{note_label} <input name="note" '
        f'value="{value("note")}" required></label> '
        '<label>State <select name="state" required>'
        '<option value="">choose open or done</option>'
        '<option value="open">open</option>'
        '<option value="done">done</option></select></label> '
        "<label>Done date (done only) "
        f'<input name="done_date" value="{value("done_date")}"></label> '
        "<label>Done by (done only) "
        f'<input name="done_by" value="{value("done_by")}"></label> '
        "<label>Done note (done only) "
        f'<input name="done_note" value="{value("done_note")}"></label>'
    )


def assignment_queue_cells(
    row: Mapping[str, object], standing: str, actions: str
) -> str:
    """The tracked-queue cells after a row's own leading cells:
    assigned date through done note, standing, and actions."""
    return (
        f"<td>{esc(row['assigned_date'])}</td>"
        f"<td>{esc(row['note'])}</td>"
        f"<td>{esc(row['state'])}</td>"
        f"<td>{esc(row['done_date'] or '')}</td>"
        f"<td>{esc(row['done_by'] or '')}</td>"
        f"<td>{esc(row['done_note'] or '')}</td>"
        f"<td>{standing}</td><td>{actions}</td></tr>"
    )


def register_reason_form(
    form: Callable[[str, str, str], str],
    action: str,
    verb: str,
    submit_label: str,
    fields: str = "",
) -> str:
    """A register row action form: why, and who recorded it.

    ``fields`` is the correction form's own inputs, rendered before
    the reason and actor every register action asks for.
    """
    return form(
        action,
        fields + f'<label>Why {verb} <input name="reason" required></label> '
        '<label>Recorded by <input name="actor" required></label>',
        submit_label,
    )
