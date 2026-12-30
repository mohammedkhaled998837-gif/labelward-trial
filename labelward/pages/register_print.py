"""Printable sheets for the batch and correction registers.

Moved out of ``register_common`` unchanged and re-exported there,
so screens keep importing these names from ``register_common``.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import TYPE_CHECKING, TypeVar

from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head

if TYPE_CHECKING:
    from ..store_admin_types import EventRow
    from ..store_batches_types import BatchRow
    from ..store_common import BatchDecisionRow, KindDecisionRow


def detail_actor_event_rows(events: Iterable[EventRow], empty_text: str) -> str:
    """A batch event register's table rows: detail, who, when."""
    return (
        "".join(
            f'<tr><td dir="auto">{esc(e["detail"] or "not recorded")}</td>'
            f'<td dir="auto">{esc(e["actor"] or "not recorded")}</td>'
            f"<td>{esc(e['created_at'])}</td></tr>"
            for e in events
        )
        or f'<tr><td colspan="3">{empty_text}</td></tr>'
    )


# The undone registers' name for the same rows.
undone_event_rows = detail_actor_event_rows


def kind_detail_actor_event_rows(events: Iterable[EventRow], empty_text: str) -> str:
    """A batch event register's table rows: kind, detail, who, when."""
    return (
        "".join(
            f"<tr><td>{esc(e['kind'])}</td>"
            f'<td dir="auto">{esc(e["detail"] or "not recorded")}</td>'
            f'<td dir="auto">{esc(e["actor"] or "not recorded")}</td>'
            f"<td>{esc(e['created_at'])}</td></tr>"
            for e in events
        )
        or f'<tr><td colspan="4">{empty_text}</td></tr>'
    )


def archived_print_note(archived_at: object) -> str:
    """The archived-batch sentence a print sheet carries."""
    return (
        " This batch is archived; the sheet prints its standing records as they are."
        if archived_at
        else ""
    )


def archived_banner(archived_at: object, archived_by: object, tail: str) -> str:
    """The archived-batch banner a print sheet carries.

    ``tail`` is what prints as recorded, in the sheet's own words
    (for example "its gold tasks print as recorded").
    """
    if not archived_at:
        return ""
    return (
        f"<p><strong>Archived</strong> at {esc(archived_at or '')} by "
        f"{esc(archived_by or '')}: this batch is read-only, and {tail}.</p>"
    )


def register_print_shell(
    *,
    title: str,
    csv_href: str,
    csv_label: str,
    counts: str,
    table: str,
    back_href: str = "/",
    back_label: str = "Back to batches",
    width: str = "56rem",
) -> bytes:
    """The shell every register print sheet shares: print head, the
    no-print back/CSV line, the title, the counts sentence, the
    table, and the sign footer. Each sheet passes its own words
    (``counts`` and ``table`` keep the sheet's line breaks), so the
    printed text is exactly what each sheet wrote inline."""
    body = (
        print_head(title, width)
        + f"""<p class="no-print"><a href="{back_href}">{back_label}</a>
<a href="{csv_href}">{csv_label}</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>{title}</h1>
<p>{counts}</p>
{table}
"""
        + PRINT_SIGN_FOOTER
    )
    return body.encode()


def corrected_counts(
    total: int, corrected: int, withdrawn: int, restored: int, intro: str
) -> str:
    """The counts sentence sheets split by corrected/withdrawn/restored share."""
    return (
        f"Decisions {total}. Corrected {corrected}.\n"
        f"Withdrawn {withdrawn}. Restored {restored}. {intro}"
    )


def batch_event_print_page(
    batch_id: int,
    batch: BatchRow,
    events: Sequence[EventRow],
    *,
    title: str,
    back_path: str,
    back_label: str,
    csv_slug: str,
    csv_label: str,
    empty_text: str,
    archived_tail: str,
    intro_lead: str,
    intro: str,
    detail_header: str,
    actor_header: str,
) -> bytes:
    """One batch event register as a clean printed sheet.

    Every such sheet is the same page in its own words: ``title``
    heads it, the no-print line links back (``back_path`` and
    ``back_label``) and to its CSV (``csv_slug``, ``csv_label``),
    ``intro_lead`` and ``intro`` state what was recorded and how
    many, and the table lists detail, actor, and when under
    ``detail_header`` and ``actor_header``, or ``empty_text`` when
    nothing is recorded. ``archived_tail`` finishes the archived
    banner. Labels and intro keep the sheet's own line breaks, so
    the printed text is exactly what each sheet wrote inline.
    Printing it records nothing.
    """
    rows = detail_actor_event_rows(events, empty_text)
    archived = archived_banner(
        batch["archived_at"], batch["archived_by"], archived_tail
    )
    body = (
        print_head(f"{title} — {esc(batch['name'])}", "56rem")
        + f'<p class="no-print"><a href="/batch/{batch_id}{back_path}">'
        + f"{back_label}</a>\n"
        + f"""<a href="/batch/{batch_id}/{csv_slug}.csv">{csv_label}</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>{title} — {esc(batch["name"])}</h1>
{archived}<p>{intro_lead} {len(events)}. {intro}</p>
<table><tr><th>{detail_header}</th>
<th>{actor_header}</th><th>When</th></tr>{rows}</table>
"""
        + PRINT_SIGN_FOOTER
    )
    return body.encode()


def all_batch_decision_print_page(
    entries: Sequence[BatchDecisionRow],
    *,
    title: str,
    csv_slug: str,
    csv_label: str,
    empty_text: str,
    intro: str,
    table_head: str,
) -> bytes:
    """One all-batch decision register as a clean printed sheet.

    Every such sheet is the same page in its own words: ``title``
    heads it, the no-print line links back to the batches and to
    its CSV (``csv_slug``, ``csv_label``), ``intro`` states what
    each entry names after the decision count, and the table
    lists batch, detail, actor, and when under ``table_head``,
    or ``empty_text`` when nothing is recorded. Labels, intro,
    and table head keep the sheet's own line breaks, so the
    printed text is exactly what each sheet wrote inline.
    Printing it records nothing.
    """
    rows = (
        "".join(
            f'<tr><td dir="auto">{esc(e["batch_name"])}</td>'
            f'<td dir="auto">{esc(e["detail"] or "not recorded")}</td>'
            f'<td dir="auto">{esc(e["actor"] or "not recorded")}</td>'
            f"<td>{esc(e['created_at'])}</td></tr>"
            for e in entries
        )
        or f'<tr><td colspan="4">{empty_text}</td></tr>'
    )
    return register_print_shell(
        title=title,
        csv_href=f"/{csv_slug}.csv",
        csv_label=csv_label,
        counts=f"Decisions {len(entries)}. {intro}",
        table=f"<table><tr>{table_head}</tr>{rows}</table>",
    )


CorrectionDecisionRowT = TypeVar("CorrectionDecisionRowT", bound=Mapping[str, object])


def correction_decision_action(row: CorrectionDecisionRowT) -> str:
    """The action one correction decision entry records, from its
    new value alone: withdrawn stays withdrawn, standing is a
    restore, and anything else is a correction."""
    if row["new_value"] == "withdrawn":
        return "withdrawn"
    if row["new_value"] == "standing":
        return "restored"
    return "corrected"


def correction_decision_print_page(
    entries: Sequence[CorrectionDecisionRowT],
    *,
    title: str,
    csv_slug: str,
    csv_label: str,
    empty_text: str,
    intro: str,
    subject_header: str,
    subject: Callable[[CorrectionDecisionRowT], str],
    action: Callable[[CorrectionDecisionRowT], str],
) -> bytes:
    """One correction decision register as a clean printed sheet.

    Every such sheet is the same page in its own words: ``title``
    heads it, the no-print line links back to the batches and to
    its CSV (``csv_slug``, ``csv_label``), the counts split the
    entries by ``action`` (corrected, withdrawn, restored), and
    ``intro`` states what each entry names. The table lists the
    action, batch, the entry's subject under ``subject_header``
    (read by ``subject``), the old and new values, the reason,
    who decided, and when, or ``empty_text`` when nothing is
    recorded. Labels and intro keep the sheet's own line breaks,
    so the printed text is exactly what each sheet wrote inline.
    Printing it changes nothing.
    """
    return decision_register_print_page(
        entries,
        title=title,
        csv_slug=csv_slug,
        csv_label=csv_label,
        empty_text=empty_text,
        intro=intro,
        subject_header=subject_header,
        subject=subject,
        action=action,
    )


def decision_register_print_page(
    entries: Sequence[CorrectionDecisionRowT],
    *,
    title: str,
    csv_slug: str,
    csv_label: str,
    empty_text: str,
    intro: str,
    subject_header: str,
    subject: Callable[[CorrectionDecisionRowT], object],
    action: Callable[[CorrectionDecisionRowT], str],
    person_header: str | None = None,
    person: Callable[[CorrectionDecisionRowT], object] | None = None,
) -> bytes:
    """The one decision-register sheet both decision print pages
    share: counts split by ``action`` (corrected, withdrawn,
    restored), then action, batch, subject, the person column
    when the sheet names one (``person_header`` read by
    ``person``), old and new values, reason, who decided, and
    when, or ``empty_text`` when nothing is recorded. Labels and
    intro keep the sheet's own line breaks, so each printed
    sheet is exactly what it wrote inline."""
    corrected = sum(1 for e in entries if action(e) == "corrected")
    withdrawn = sum(1 for e in entries if action(e) == "withdrawn")
    restored = sum(1 for e in entries if action(e) == "restored")

    def person_cell(entry: CorrectionDecisionRowT) -> str:
        if person is None:
            return ""
        return f'<td dir="auto">{esc(person(entry))}</td>'

    rows = (
        "".join(
            f"<tr><td>{esc(action(e))}</td>"
            f'<td dir="auto">{esc(e["batch_name"])}</td>'
            f'<td dir="auto">{esc(subject(e))}</td>'
            f"{person_cell(e)}"
            f'<td dir="auto">{esc(e["old_value"])} -&gt; '
            f"{esc(e['new_value'])}</td>"
            f'<td dir="auto">{esc(e["reason"])}</td>'
            f'<td dir="auto">{esc(e["actor"])}</td>'
            f"<td>{esc(e['created_at'])}</td></tr>"
            for e in entries
        )
        or f'<tr><td colspan="{8 if person is not None else 7}">{empty_text}</td></tr>'
    )
    if person is None:
        head_tail = "<th>Change (as recorded)</th><th>Reason</th><th>By</th>\n"
    else:
        head_tail = (
            f"<th>{person_header}</th><th>Change (as recorded)</th>"
            "<th>Reason</th>\n<th>By</th>"
        )
    return register_print_shell(
        title=title,
        csv_href=f"/{csv_slug}.csv",
        csv_label=csv_label,
        counts=corrected_counts(len(entries), corrected, withdrawn, restored, intro),
        table=(
            f"<table><tr><th>Action</th><th>Batch</th><th>{subject_header}</th>\n"
            f"{head_tail}"
            f"<th>When</th></tr>{rows}</table>"
        ),
    )


def kind_decision_print_page(
    entries: Sequence[KindDecisionRow],
    *,
    actions: Mapping[str, str],
    title: str,
    csv_slug: str,
    csv_label: str,
    empty_text: str,
    first_count_label: str,
    second_count_label: str,
    intro: str,
    not_recorded_fallback: bool,
) -> bytes:
    """One all-batch kind-decision register as a clean printed sheet.

    Every such sheet is the same page in its own words: ``title``
    heads it, the no-print line links back to the batches and to
    its CSV (``csv_slug``, ``csv_label``), the counts split the
    entries by the two kinds of ``actions`` in its own order
    (``first_count_label``, ``second_count_label``), ``intro``
    states what each entry names, and the table lists the action
    label from ``actions``, batch, detail, who decided, and when,
    or ``empty_text`` when nothing is recorded. An unrecorded
    detail or actor prints blank, unless the sheet passes
    ``not_recorded_fallback`` and it prints ``not recorded``;
    each sheet states which. Labels and intro keep the sheet's
    own line breaks, so the printed text is exactly what each
    sheet wrote inline. Printing it records nothing.
    """
    kind_one, kind_two = actions
    first = sum(1 for e in entries if e["kind"] == kind_one)
    second = sum(1 for e in entries if e["kind"] == kind_two)

    def recorded(value: str) -> str:
        if not_recorded_fallback:
            value = value or "not recorded"
        return esc(value)

    rows = (
        "".join(
            f"<tr><td>{esc(actions[e['kind']])}</td>"
            f'<td dir="auto">{esc(e["batch_name"])}</td>'
            f'<td dir="auto">{recorded(e["detail"])}</td>'
            f'<td dir="auto">{recorded(e["actor"])}</td>'
            f"<td>{esc(e['created_at'])}</td></tr>"
            for e in entries
        )
        or f'<tr><td colspan="5">{empty_text}</td></tr>'
    )
    return register_print_shell(
        title=title,
        csv_href=f"/{csv_slug}.csv",
        csv_label=csv_label,
        counts=(
            f"Decisions {len(entries)}. {first_count_label} {first}.\n"
            f"{second_count_label} {second}. {intro}"
        ),
        table=(
            "<table><tr><th>Action</th><th>Batch</th>"
            "<th>Detail (as recorded)</th>\n"
            f"<th>By</th><th>When</th></tr>{rows}</table>"
        ),
    )
