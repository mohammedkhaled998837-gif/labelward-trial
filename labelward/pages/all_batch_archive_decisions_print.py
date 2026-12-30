"""Printable all-batch batch-archive decisions register and CSV.

Both read the same batch-archived / batch-restored events the
batch screens recorded, across batches, newest first, so the paper
register cannot disagree with the record. The per-batch archive
decisions sheet covers one batch, so who archived or restored each
batch and why otherwise has no one paper trace across the whole
operation.
"""

from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..median_common import median_count_text, median_of_counts, median_per_name
from ..store_batch_archive import BatchArchiveDecisionRow4044
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import decision_csv

_DECISIONS4044 = {"batch-archived": "archived", "batch-restored": "restored"}


def median_decisions_per_batch(
    entries: Sequence[BatchArchiveDecisionRow4044],
) -> Fraction | None:
    """Median recorded archive/restore decision count per batch
    named in the register: each such batch weighted equally
    (batch names are unique, so counting by the printed name
    counts batches); the middle count, or the mean of the two
    middle counts for an even batch count (NIST/SEMATECH
    e-Handbook of Statistical Methods, 1.3.5.1 Measures of
    Location). A batch with no recorded decision is not in the
    register and is not invented as a zero; with no decision at
    all the median is undefined, never 0. No typical decision
    count is invented."""
    return median_of_counts(Counter(e["batch_name"] for e in entries).values())


def median_decisions_per_batch_text(
    entries: Sequence[BatchArchiveDecisionRow4044],
) -> str:
    return median_count_text(median_decisions_per_batch(entries))


def median_all_archive_decisions_per_actor(
    entries: Sequence[BatchArchiveDecisionRow4044],
) -> Fraction | None:
    """Median recorded archive/restore decision count per named
    actor across batches in the register: each such actor
    weighted equally; the middle count, or the mean of the two
    middle counts for an even actor count (NIST/SEMATECH
    e-Handbook of Statistical Methods, 1.3.5.1 Measures of
    Location). A decision with no recorded actor stays outside
    the median, with no actor invented for it; an actor with no
    recorded decision is not invented as a zero; with no named
    actor at all the median is undefined, never 0. No typical
    decision count is invented."""
    return median_per_name((e["actor"] for e in entries), strip_names=True)


def median_all_archive_decisions_per_actor_text(
    entries: Sequence[BatchArchiveDecisionRow4044],
) -> str:
    return median_count_text(median_all_archive_decisions_per_actor(entries))


class AllBatchArchiveDecisionsPrintStore4044(Protocol):
    def list_batch_archive_decision_events4044(
        self,
    ) -> list[BatchArchiveDecisionRow4044]: ...


class AllBatchArchiveDecisionsPrintPagesMixin4044:
    if TYPE_CHECKING:

        @property
        def store(self) -> AllBatchArchiveDecisionsPrintStore4044: ...

    def _all_batch_archive_decisions_register4044(
        self,
    ) -> list[BatchArchiveDecisionRow4044]:
        return self.store.list_batch_archive_decision_events4044()

    def all_batch_archive_decisions_print_page4044(self) -> bytes:
        """Every recorded batch archive/restore decision as a clean
        printed sheet: each entry newest first as recorded; no
        form. Printing it archives or restores nothing."""
        entries = self._all_batch_archive_decisions_register4044()
        median_text = median_decisions_per_batch_text(entries)
        actor_median_text = median_all_archive_decisions_per_actor_text(entries)
        archived = sum(1 for e in entries if e["kind"] == "batch-archived")
        restored = len(entries) - archived
        rows = (
            "".join(
                f'<tr><td dir="auto">{esc(e["batch_name"])}</td>'
                f"<td>{esc(_DECISIONS4044[e['kind']])}</td>"
                f'<td dir="auto">{esc(e["detail"] or "not recorded")}</td>'
                f'<td dir="auto">{esc(e["actor"] or "not recorded")}</td>'
                f"<td>{esc(e['created_at'])}</td></tr>"
                for e in entries
            )
            or '<tr><td colspan="5">No batch archive decision has '
            "been recorded.</td></tr>"
        )
        body = (
            print_head("Printable batch-archive decisions", "56rem")
            + f"""<p class="no-print"><a href="/">Back to batches</a>
<a href="/batch-archive-decisions.csv">Download batch-archive
decisions as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable batch-archive decisions</h1>
<p>Decisions {len(entries)}: Archived {archived},
Restored {restored}. Median decisions per batch: {median_text}
(the middle recorded archive/restore decision count per batch
named in this register, each such batch weighted equally;
NIST/SEMATECH e-Handbook 1.3.5.1, no typical decision count
imposed).
Median archive decisions per actor across batches: {actor_median_text}
(the middle recorded archive/restore decision count per named
actor across batches, each such actor weighted equally; a
decision with no recorded actor stays outside). Each entry
names the batch as recorded now,
the decision, the recorded detail with the reason, and who made
it, newest first, read now; printing it archives or restores
nothing.</p>
<table><tr><th>Batch</th><th>Decision</th>
<th>Detail (as recorded)</th><th>By</th><th>When</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def all_batch_archive_decisions_csv4044(self) -> str:
        """One row per recorded entry, same rows as the sheet."""
        entries = self._all_batch_archive_decisions_register4044()
        return decision_csv(
            entries,
            kind_header="decision",
            kind_labels=_DECISIONS4044,
            extra_column=(
                "median_decisions_per_batch",
                median_decisions_per_batch_text(entries),
            ),
            extra_columns=(
                (
                    "median_all_archive_decisions_per_actor",
                    median_all_archive_decisions_per_actor_text(entries),
                ),
            ),
        )
