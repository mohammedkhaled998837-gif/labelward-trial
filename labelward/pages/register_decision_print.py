"""Printable sheets for the decision registers.

Moved out of ``register_common`` unchanged and re-exported there,
so screens keep importing these names from ``register_common``.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import TYPE_CHECKING, TypeVar

from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_print import corrected_counts, register_print_shell

if TYPE_CHECKING:
    from ..store_admin_types import EventRow
    from ..store_common import ActionDecisionRow


QueueDecisionRowT = TypeVar("QueueDecisionRowT", bound=Mapping[str, object])


def queue_decision_print_page(
    entries: Sequence[QueueDecisionRowT],
    *,
    title: str,
    csv_slug: str,
    csv_label: str,
    empty_text: str,
    intro: str,
    subject_header: str,
    person_header: str,
    subject_key: str,
    person_key: str,
    action: Callable[[QueueDecisionRowT], str],
) -> bytes:
    """One queue decision register as a clean printed sheet.

    Every such sheet is the same page in its own words: ``title``
    heads it, the no-print line links back to the batches and to
    its CSV (``csv_slug``, ``csv_label``), the counts split the
    entries by ``action`` (corrected, withdrawn, restored), and
    ``intro`` states what each entry names. The table lists the
    action, batch, the entry's subject under ``subject_header``
    (read from the row's ``subject_key``), its person under
    ``person_header`` (read from ``person_key``), the old and new
    values, the reason, who decided, and when, or ``empty_text``
    when nothing is recorded. Labels and intro keep the sheet's
    own line breaks, so the printed text is exactly what each
    sheet wrote inline. Printing it changes nothing.
    """
    corrected = sum(1 for e in entries if action(e) == "corrected")
    withdrawn = sum(1 for e in entries if action(e) == "withdrawn")
    restored = sum(1 for e in entries if action(e) == "restored")
    rows = (
        "".join(
            f"<tr><td>{esc(action(e))}</td>"
            f'<td dir="auto">{esc(e["batch_name"])}</td>'
            f'<td dir="auto">{esc(e[subject_key])}</td>'
            f'<td dir="auto">{esc(e[person_key])}</td>'
            f'<td dir="auto">{esc(e["old_value"])} -&gt; '
            f"{esc(e['new_value'])}</td>"
            f'<td dir="auto">{esc(e["reason"])}</td>'
            f'<td dir="auto">{esc(e["actor"])}</td>'
            f"<td>{esc(e['created_at'])}</td></tr>"
            for e in entries
        )
        or f'<tr><td colspan="8">{empty_text}</td></tr>'
    )
    return register_print_shell(
        title=title,
        csv_href=f"/{csv_slug}.csv",
        csv_label=csv_label,
        counts=corrected_counts(len(entries), corrected, withdrawn, restored, intro),
        table=(
            f"<table><tr><th>Action</th><th>Batch</th><th>{subject_header}</th>\n"
            f"<th>{person_header}</th><th>Change (as recorded)</th><th>Reason</th>\n"
            f"<th>By</th><th>When</th></tr>{rows}</table>"
        ),
    )


def detail_event_print_page(
    entries: Sequence[EventRow],
    *,
    title: str,
    back_path: str,
    back_label: str,
    csv_path: str,
    csv_label: str,
    empty_text: str,
    total_label: str,
    first_kind: str,
    first_count_label: str,
    second_count_label: str,
    intro: str,
    detail_header: str,
    action: Callable[[EventRow], str],
) -> bytes:
    """One detail event register as a clean printed sheet.

    Every such sheet is the same page in its own words: ``title``
    heads it, the no-print line links back (``back_path`` and
    ``back_label``) and to its CSV (``csv_path``, ``csv_label``),
    the counts split the entries into ``first_kind`` and the rest
    (``total_label``, ``first_count_label``,
    ``second_count_label``), ``intro`` states what each entry
    names, and the table lists the ``action`` label, the detail
    under ``detail_header``, who decided, and when, or
    ``empty_text`` when nothing is recorded. The count labels
    carry their own leading separator (a space or a line break),
    and labels and intro keep the sheet's own line breaks, so the
    printed text is exactly what each sheet wrote inline.
    Printing it changes nothing.
    """
    first = sum(1 for e in entries if e["kind"] == first_kind)
    second = len(entries) - first
    rows = (
        "".join(
            f"<tr><td>{action(e)}</td>"
            f'<td dir="auto">{esc(e["detail"] or "not recorded")}</td>'
            f'<td dir="auto">{esc(e["actor"] or "not recorded")}</td>'
            f"<td>{esc(e['created_at'])}</td></tr>"
            for e in entries
        )
        or f'<tr><td colspan="4">{empty_text}</td></tr>'
    )
    counts = (
        f"{total_label} {len(entries)}.{first_count_label} {first}."
        f"{second_count_label} {second}. {intro}"
    )
    return register_print_shell(
        title=title,
        back_href=back_path,
        back_label=back_label,
        csv_href=csv_path,
        csv_label=csv_label,
        counts=counts,
        table=(
            f"<table><tr><th>Action</th><th>{detail_header}</th>\n"
            f"<th>By</th><th>When</th></tr>{rows}</table>"
        ),
    )


def batch_action_detail_actor_event_rows(
    entries: Iterable[ActionDecisionRow], empty_text: str
) -> str:
    """An all-batch decision register's table rows: batch, action,
    recorded detail, who, when; an unrecorded detail or actor
    prints ``not recorded``."""
    return (
        "".join(
            f'<tr><td dir="auto">{esc(e["batch_name"])}</td>'
            f"<td>{esc(e['action'])}</td>"
            f'<td dir="auto">{esc(e["detail"] or "not recorded")}</td>'
            f'<td dir="auto">{esc(e["actor"] or "not recorded")}</td>'
            f"<td>{esc(e['created_at'])}</td></tr>"
            for e in entries
        )
        or f'<tr><td colspan="5">{empty_text}</td></tr>'
    )


def all_action_decision_print_page(
    entries: Sequence[ActionDecisionRow],
    *,
    first_action: str,
    second_action: str,
    first_count_label: str,
    second_count_label: str,
    title: str,
    csv_slug: str,
    csv_label: str,
    empty_text: str,
    intro: str,
) -> bytes:
    """One all-batch action-decision register as a clean printed sheet.

    Every such sheet is the same page in its own words: ``title``
    heads it, the no-print line links back to the batches and to
    its CSV (``csv_slug``, ``csv_label``), the counts split the
    entries by their recorded action (``first_action``,
    ``second_action``, counted under ``first_count_label`` and
    ``second_count_label``), ``intro`` states what each entry
    names, and the table lists the batch, the action, the
    recorded detail, who decided, and when, or ``empty_text``
    when nothing is recorded. An unrecorded detail or actor
    prints ``not recorded``. Labels and intro keep the sheet's
    own line breaks, so the printed text is exactly what each
    sheet wrote inline. Printing it records nothing.
    """
    first = sum(1 for e in entries if e["action"] == first_action)
    second = sum(1 for e in entries if e["action"] == second_action)
    rows = batch_action_detail_actor_event_rows(entries, empty_text)
    return register_print_shell(
        title=title,
        csv_href=f"/{csv_slug}.csv",
        csv_label=csv_label,
        counts=(
            f"Decisions {len(entries)} = {first_count_label} {first} + "
            f"{second_count_label} {second}. {intro}"
        ),
        table=(
            "<table><tr><th>Batch</th><th>Action</th>\n"
            "<th>Detail (as recorded)</th><th>By</th>"
            f"<th>When</th></tr>{rows}</table>"
        ),
    )


ValueChangeDecisionRowT = TypeVar("ValueChangeDecisionRowT", bound=Mapping[str, object])


def value_change_decision_print_page(
    entries: Sequence[ValueChangeDecisionRowT],
    *,
    title: str,
    csv_slug: str,
    csv_label: str,
    empty_text: str,
    intro: str,
    subject_header: str,
    detail_header: str,
    subject_key: str,
    detail_key: str,
    subject_dir_auto: bool,
) -> bytes:
    """One value-change decision register as a clean printed sheet.

    Every such sheet is the same page in its own words: ``title``
    heads it, the no-print line links back to the batches and to
    its CSV (``csv_slug``, ``csv_label``), the counts split the
    entries by their recorded action (corrected, withdrawn,
    restored), and ``intro`` states what each entry names. The
    table lists the action, batch, the entry's subject under
    ``subject_header`` (read from the row's ``subject_key``), its
    detail under ``detail_header`` (read from ``detail_key``),
    the old and new values, the reason, who decided, and when,
    or ``empty_text`` when nothing is recorded. The sheets differ
    in one cell: the calibration sheet prints its session cell
    with ``dir="auto"`` and the review turnaround sheet prints
    its subject cell without it, so ``subject_dir_auto`` states
    each sheet's own choice explicitly and is never normalized
    to match. Labels and intro keep the sheet's own line breaks,
    so the printed text is exactly what each sheet wrote inline.
    Printing it changes nothing.
    """
    corrected = sum(1 for e in entries if e["action"] == "corrected")
    withdrawn = sum(1 for e in entries if e["action"] == "withdrawn")
    restored = sum(1 for e in entries if e["action"] == "restored")
    rows = (
        "".join(
            f"<tr><td>{esc(e['action'])}</td>"
            f'<td dir="auto">{esc(e["batch_name"])}</td>'
            + (
                f'<td dir="auto">{esc(e[subject_key])}</td>'
                if subject_dir_auto
                else f"<td>{esc(e[subject_key])}</td>"
            )
            + f'<td dir="auto">{esc(e[detail_key])}</td>'
            f'<td dir="auto">{esc(e["old_value"])} -&gt; '
            f"{esc(e['new_value'])}</td>"
            f'<td dir="auto">{esc(e["reason"])}</td>'
            f'<td dir="auto">{esc(e["actor"])}</td>'
            f"<td>{esc(e['created_at'])}</td></tr>"
            for e in entries
        )
        or f'<tr><td colspan="8">{empty_text}</td></tr>'
    )
    return register_print_shell(
        title=title,
        width="64rem",
        csv_href=f"/{csv_slug}.csv",
        csv_label=csv_label,
        counts=corrected_counts(len(entries), corrected, withdrawn, restored, intro),
        table=(
            f"<table><tr><th>Action</th><th>Batch</th><th>{subject_header}</th>\n"
            f"<th>{detail_header}</th><th>Change (as recorded)</th><th>Reason</th>\n"
            f"<th>By</th><th>When</th></tr>{rows}</table>"
        ),
    )


def two_kind_decision_print_page(
    decisions: Sequence[EventRow],
    *,
    action_labels: Mapping[str, str],
    first_kind: str,
    empty_text: str,
    title: str,
    nav_block: str,
    total_label: str,
    first_label: str,
    second_label: str,
    intro: str,
    first_header: str,
    detail_header: str,
) -> bytes:
    """One two-kind decision register as a clean printed sheet.

    Every such sheet is the same page in its own words: ``title``
    heads it, ``nav_block`` is its no-print back/CSV links, the
    counts split the decisions into ``first_kind`` under
    ``first_label`` and everything else under ``second_label``
    (so a kind the sheet does not name counts in the second
    bucket and prints its raw kind), ``intro`` states what each
    decision names, and the table lists the action (named by
    ``action_labels``), the recorded detail, who decided, and
    when, or ``empty_text`` when nothing is recorded. An
    unrecorded detail or actor prints ``not recorded``. Nav and
    intro keep the sheet's own line breaks, so the printed text
    is exactly what each sheet wrote inline. Printing it
    changes nothing.
    """
    first = sum(1 for e in decisions if e["kind"] == first_kind)
    second = len(decisions) - first
    rows = (
        "".join(
            f"<tr><td>{esc(action_labels.get(e['kind'], e['kind']))}</td>"
            f'<td dir="auto">{esc(e["detail"] or "not recorded")}</td>'
            f'<td dir="auto">{esc(e["actor"] or "not recorded")}</td>'
            f"<td>{esc(e['created_at'])}</td></tr>"
            for e in decisions
        )
        or f'<tr><td colspan="4">{empty_text}</td></tr>'
    )
    body = (
        print_head(title, "56rem")
        + f"""<p class="no-print">{nav_block}
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>{title}</h1>
<p>{total_label} {len(decisions)}: {first_label} {first} · \
{second_label} {second}.
{intro}</p>
<table><tr><th>{first_header}</th><th>{detail_header}</th>
<th>By</th><th>When</th></tr>{rows}</table>
"""
        + PRINT_SIGN_FOOTER
    )
    return body.encode()


def four_kind_decision_print_page(
    decisions: Sequence[EventRow],
    *,
    kinds: tuple[str, str, str, str],
    action: Callable[[EventRow], str],
    empty_row: str,
    title: str,
    nav_block: str,
    count_segments: tuple[str, str, str, str],
    tail: str,
) -> bytes:
    """One four-kind decision register as a clean printed sheet.

    Every such sheet is the same page in its own words: ``title``
    heads it, ``nav_block`` carries the no-print line, the heading,
    and the opening of the counts sentence exactly as the sheet
    wrote them, the counts split the entries by the four recorded
    ``kinds`` under the sheet's own ``count_segments`` (punctuation
    and line breaks included, never normalised), and ``tail``
    states what each entry names and heads the table. A decision
    of any other kind counts in the total only, in none of the
    four buckets. The table lists the action (``action`` names it
    as the sheet does), the recorded detail, who decided, and
    when, or ``empty_row`` when nothing is recorded. An
    unrecorded detail or actor prints ``not recorded``. Printing
    it changes nothing.
    """
    counts = [sum(1 for e in decisions if e["kind"] == kind) for kind in kinds]
    rows = (
        "".join(
            f"<tr><td>{esc(action(e))}</td>"
            f'<td dir="auto">{esc(e["detail"] or "not recorded")}</td>'
            f'<td dir="auto">{esc(e["actor"] or "not recorded")}</td>'
            f"<td>{esc(e['created_at'])}</td></tr>"
            for e in decisions
        )
        or empty_row
    )
    body = (
        print_head(title, "56rem")
        + nav_block
        + f"{len(decisions)}{count_segments[0]}{counts[0]}"
        f"{count_segments[1]}{counts[1]}"
        f"{count_segments[2]}{counts[2]}"
        f"{count_segments[3]}{counts[3]}{tail}{rows}</table>\n" + PRINT_SIGN_FOOTER
    )
    return body.encode()
