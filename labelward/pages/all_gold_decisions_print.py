"""Printable all-batch gold decisions register and CSV.

Both read the same gold_added, gold_imported, gold_assigned,
gold_withdrawn, and gold_restored events the batch screens
recorded, across batches, newest first, so the paper register
cannot disagree with the record. The per-batch gold events sheet
covers one batch, so who added, imported, assigned, withdrew, or
restored each gold task otherwise has no one paper trace across
the whole operation.
"""

from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..median_common import median_count_text, median_of_counts, median_per_name
from ..store_gold import GoldDecisionRow4025
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import decision_csv


def median_gold_decisions_per_batch(
    entries: Sequence[GoldDecisionRow4025],
) -> Fraction | None:
    """Median recorded gold decision count per batch named in
    the register: each such batch weighted equally (batch names
    are unique, so counting by the printed name counts batches);
    the middle count, or the mean of the two middle counts for
    an even batch count (NIST/SEMATECH e-Handbook of Statistical
    Methods, 1.3.5.1 Measures of Location). A batch with no
    recorded gold decision is not in the register and is not
    invented as a zero; with no decision at all the median is
    undefined, never 0. No typical decision count is invented."""
    return median_of_counts(Counter(e["batch_name"] for e in entries).values())


def median_gold_decisions_per_batch_text(
    entries: Sequence[GoldDecisionRow4025],
) -> str:
    return median_count_text(median_gold_decisions_per_batch(entries))


def median_all_gold_decisions_per_actor(
    entries: Sequence[GoldDecisionRow4025],
) -> Fraction | None:
    """Median recorded gold decision count per named actor across
    batches in the register: each such actor weighted equally;
    the middle count, or the mean of the two middle counts for
    an even actor count (NIST/SEMATECH e-Handbook of Statistical
    Methods, 1.3.5.1 Measures of Location). A decision with no
    recorded actor stays outside the median, with no actor
    invented for it; an actor with no recorded decision is not
    invented as a zero; with no named actor at all the median
    is undefined, never 0. No typical decision count is
    invented."""
    return median_per_name((e["actor"] for e in entries), strip_names=True)


def median_all_gold_decisions_per_actor_text(
    entries: Sequence[GoldDecisionRow4025],
) -> str:
    return median_count_text(median_all_gold_decisions_per_actor(entries))


class AllGoldDecisionsPrintStore4025(Protocol):
    def list_gold_decision_events4025(
        self,
    ) -> list[GoldDecisionRow4025]: ...


class AllGoldDecisionsPrintPagesMixin4025:
    if TYPE_CHECKING:

        @property
        def store(self) -> AllGoldDecisionsPrintStore4025: ...

    def _all_gold_decisions_register4025(
        self,
    ) -> list[GoldDecisionRow4025]:
        return self.store.list_gold_decision_events4025()

    def all_gold_decisions_print_page4025(self) -> bytes:
        """Every recorded gold decision as a clean printed
        sheet: each entry newest first as recorded; no form.
        Printing it changes no gold task."""
        entries = self._all_gold_decisions_register4025()
        median_text = median_gold_decisions_per_batch_text(entries)
        actor_median_text = median_all_gold_decisions_per_actor_text(entries)
        counts = {
            action: sum(1 for e in entries if e["action"] == action)
            for action in ("added", "imported", "assigned", "withdrawn", "restored")
        }
        counts_line = (
            f"Decisions {len(entries)} = added {counts['added']} "
            f"+ imported {counts['imported']} "
            f"+ assigned {counts['assigned']} "
            f"+ withdrawn {counts['withdrawn']} "
            f"+ restored {counts['restored']}."
        )
        rows = (
            "".join(
                f'<tr><td dir="auto">{esc(e["batch_name"])}</td>'
                f"<td>{esc(e['action'])}</td>"
                f'<td dir="auto">{esc(e["detail"] or "not recorded")}</td>'
                f'<td dir="auto">{esc(e["actor"] or "not recorded")}</td>'
                f"<td>{esc(e['created_at'])}</td></tr>"
                for e in entries
            )
            or '<tr><td colspan="5">No gold decision has been recorded.</td></tr>'
        )
        body = (
            print_head("Printable gold decisions", "56rem")
            + f"""<p class="no-print"><a href="/">Back to batches</a>
<a href="/gold-decisions.csv">Download gold
decisions as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable gold decisions</h1>
<p>{counts_line} Median gold decisions per batch: {median_text}
(the middle recorded gold added/imported/assigned/withdrawn/restored
decision count per batch named in this register, each such
batch weighted equally; NIST/SEMATECH e-Handbook 1.3.5.1, no
typical decision count imposed).
Median gold decisions per actor across batches: {actor_median_text}
(the middle recorded gold decision count per named actor across
batches, each such actor weighted equally; a decision with no
recorded actor stays outside). Each entry
names the batch as recorded now, the action, the recorded detail,
and who decided, newest first, read now; printing it changes no
gold task.</p>
<table><tr><th>Batch</th><th>Action</th>
<th>Detail (as recorded)</th><th>By</th><th>When</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def all_gold_decisions_csv4025(self) -> str:
        """One row per recorded entry, same rows as the sheet."""
        entries = self._all_gold_decisions_register4025()
        return decision_csv(
            entries,
            kind_header="action",
            extra_column=(
                "median_gold_decisions_per_batch",
                median_gold_decisions_per_batch_text(entries),
            ),
            extra_columns=(
                (
                    "median_all_gold_decisions_per_actor",
                    median_all_gold_decisions_per_actor_text(entries),
                ),
            ),
        )
