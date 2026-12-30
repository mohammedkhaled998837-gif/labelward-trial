"""Printable guideline decisions register sheet and CSV.

Both read the same guideline_version_history rows the version and
acknowledgement correction, withdrawal, and restore decisions
recorded, newest first, so the paper register cannot disagree with
the screen; the guideline version sheet shows current standing
only, so past decisions otherwise vanish from every screen.
"""

import csv
import io
from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..median_common import median_count_text, median_per_name
from ..store_common import _csv_cell
from ..store_guideline_version import GuidelineDecisionRow
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head

_DECISIONS3959 = (
    "version corrected",
    "version withdrawn",
    "version restored",
    "acknowledgement corrected",
    "acknowledgement withdrawn",
    "acknowledgement restored",
)


def median_guideline_decisions_per_batch(
    entries: Sequence[GuidelineDecisionRow],
) -> Fraction | None:
    """Median recorded guideline decision count per batch named
    in the register: each such batch weighted equally (batch
    names are unique, so counting by the printed name counts
    batches); the middle count, or the mean of the two middle
    counts for an even batch count (NIST/SEMATECH e-Handbook of
    Statistical Methods, 1.3.5.1 Measures of Location). A batch
    with no recorded guideline decision is not in the register
    and is not invented as a zero; with no decision at all the
    median is undefined, never 0. No typical decision count is
    invented."""
    counts = sorted(Counter(e["batch"] for e in entries).values())
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_guideline_decisions_per_batch_text(
    entries: Sequence[GuidelineDecisionRow],
) -> str:
    return median_count_text(median_guideline_decisions_per_batch(entries))


def median_all_guideline_decisions_per_actor(
    entries: Sequence[GuidelineDecisionRow],
) -> Fraction | None:
    """Median recorded guideline decision count per named actor
    across batches in the register: each such actor weighted
    equally; the middle count, or the mean of the two middle
    counts for an even actor count (NIST/SEMATECH e-Handbook of
    Statistical Methods, 1.3.5.1 Measures of Location). A
    decision with no recorded actor stays outside the median,
    with no actor invented for it; an actor with no recorded
    decision is not invented as a zero; with no named actor at
    all the median is undefined, never 0. No typical decision
    count is invented."""
    return median_per_name((e["actor"] for e in entries), strip_names=True)


def median_all_guideline_decisions_per_actor_text(
    entries: Sequence[GuidelineDecisionRow],
) -> str:
    return median_count_text(median_all_guideline_decisions_per_actor(entries))


class GuidelineDecisionsPrintStore(Protocol):
    def list_guideline_decision_events(self) -> list[GuidelineDecisionRow]: ...


class GuidelineDecisionsPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> GuidelineDecisionsPrintStore: ...

    def _guideline_decisions_register3959(self) -> list[GuidelineDecisionRow]:
        return self.store.list_guideline_decision_events()

    def guideline_decisions_print_page(self) -> bytes:
        """Every guideline version and acknowledgement corrected,
        withdrawn, and restored as a clean printed sheet, newest
        first; no form. Printing it corrects and restores nothing."""
        decisions = self._guideline_decisions_register3959()
        counts = {
            kind: sum(1 for e in decisions if e["decision"] == kind)
            for kind in _DECISIONS3959
        }
        rows = (
            "".join(
                f"<tr><td>{esc(e['decision'])}</td>"
                f'<td dir="auto">{esc(e["batch"])}</td>'
                f'<td dir="auto">{esc(e["version"])}</td>'
                f'<td dir="auto">{esc(e["acknowledgement"] or "not recorded")}</td>'
                f'<td dir="auto">{esc(e["old_value"])} to '
                f"{esc(e['new_value'])}</td>"
                f'<td dir="auto">{esc(e["reason"])}</td>'
                f'<td dir="auto">{esc(e["actor"])}</td>'
                f"<td>{esc(e['created_at'])}</td></tr>"
                for e in decisions
            )
            or '<tr><td colspan="8">No guideline version or '
            "acknowledgement has been corrected, withdrawn, or "
            "restored yet.</td></tr>"
        )
        summary = " · ".join(f"{kind} {counts[kind]}" for kind in _DECISIONS3959)
        median_text = median_guideline_decisions_per_batch_text(decisions)
        actor_median_text = median_all_guideline_decisions_per_actor_text(decisions)
        body = (
            print_head("Printable guideline decisions", "64rem")
            + f"""<p class="no-print"><a href="/guideline/decisions.csv">Download
guideline decisions as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable guideline decisions</h1>
<p>Decisions {len(decisions)}: {summary}.
Median guideline decisions per batch: {median_text}
(the middle recorded guideline version/acknowledgement decision
count per batch named in this register, each such batch weighted
equally; NIST/SEMATECH e-Handbook 1.3.5.1, no typical decision
count imposed).
Median guideline decisions per actor across batches: {actor_median_text}
(the middle recorded guideline version/acknowledgement decision
count per named actor across batches, each such actor weighted
equally; a decision with no recorded actor stays outside).
Every guideline version and acknowledgement corrected, withdrawn,
and restored stays on record here, newest first, read now.
Printing it corrects, withdraws, and restores nothing.</p>
<table><tr><th>Decision</th><th>Batch</th><th>Version</th>
<th>Acknowledgement</th><th>From to</th><th>Reason (as recorded)</th>
<th>By</th><th>When</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def guideline_decisions_csv(self) -> str:
        """One row per decision, same rows as the sheet."""
        decisions = self._guideline_decisions_register3959()
        median_text = median_guideline_decisions_per_batch_text(decisions)
        actor_median_text = median_all_guideline_decisions_per_actor_text(decisions)
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "decision",
                "batch",
                "version",
                "acknowledgement",
                "from",
                "to",
                "reason",
                "by",
                "when",
                "median_guideline_decisions_per_batch",
                "median_all_guideline_decisions_per_actor",
            ]
        )
        for event in decisions:
            writer.writerow(
                [
                    event["decision"],
                    _csv_cell(event["batch"]),
                    _csv_cell(event["version"]),
                    _csv_cell(event["acknowledgement"] or "not recorded"),
                    _csv_cell(event["old_value"]),
                    _csv_cell(event["new_value"]),
                    _csv_cell(event["reason"]),
                    _csv_cell(event["actor"]),
                    event["created_at"],
                    median_text,
                    actor_median_text,
                ]
            )
        return out.getvalue()
