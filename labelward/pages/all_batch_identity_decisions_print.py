"""Printable all-batch batch-identity decisions register and CSV.

Both read the same batch_renamed / batch_deleted events the batch
screens recorded, across batches, newest first, so the paper
register cannot disagree with the record. The per-batch name
history and the deleted-batches register each cover one side, so
every rename and reversed import otherwise has no one paper trace
across the whole operation.
"""

from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..median_common import median_count_text, median_of_counts, median_per_name
from ..store_work_manage import BatchIdentityDecisionRow4040
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import decision_csv

_DECISION_LABELS4040 = {
    "batch_renamed": "renamed",
    "batch_deleted": "deleted",
}


def median_batch_identity_decisions_per_batch(
    entries: Sequence[BatchIdentityDecisionRow4040],
) -> Fraction | None:
    """Median recorded batch-identity decision count per batch
    named in the register: each such batch weighted equally
    (batch names are unique, so counting by the printed name
    counts batches; a deleted batch joins to no name, so its
    recorded detail names it and is its printed key); the
    middle count, or the mean of the two middle counts for an
    even batch count (NIST/SEMATECH e-Handbook of Statistical
    Methods, 1.3.5.1 Measures of Location). A batch with no
    recorded batch-identity decision is not in the register
    and is not invented as a zero; with no decision at all
    the median is undefined, never 0. No typical decision
    count is invented."""
    return median_of_counts(
        Counter(e["batch_name"] or e["detail"] for e in entries).values()
    )


def median_batch_identity_decisions_per_batch_text(
    entries: Sequence[BatchIdentityDecisionRow4040],
) -> str:
    return median_count_text(median_batch_identity_decisions_per_batch(entries))


def median_all_batch_identity_decisions_per_actor(
    entries: Sequence[BatchIdentityDecisionRow4040],
) -> Fraction | None:
    """Median recorded batch-identity decision count per named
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


def median_all_batch_identity_decisions_per_actor_text(
    entries: Sequence[BatchIdentityDecisionRow4040],
) -> str:
    return median_count_text(median_all_batch_identity_decisions_per_actor(entries))


class AllBatchIdentityDecisionsPrintStore4040(Protocol):
    def list_batch_identity_decision_events4040(
        self,
    ) -> list[BatchIdentityDecisionRow4040]: ...


class AllBatchIdentityDecisionsPrintPagesMixin4040:
    if TYPE_CHECKING:

        @property
        def store(self) -> AllBatchIdentityDecisionsPrintStore4040: ...

    def _all_batch_identity_decisions_register4040(
        self,
    ) -> list[BatchIdentityDecisionRow4040]:
        return self.store.list_batch_identity_decision_events4040()

    def all_batch_identity_decisions_print_page4040(self) -> bytes:
        """Every recorded batch rename and deletion as a clean
        printed sheet: each entry newest first as recorded; no
        form. Printing it renames and deletes nothing."""
        entries = self._all_batch_identity_decisions_register4040()
        median_text = median_batch_identity_decisions_per_batch_text(entries)
        actor_median_text = median_all_batch_identity_decisions_per_actor_text(entries)
        renamed = sum(1 for e in entries if e["kind"] == "batch_renamed")
        deleted = sum(1 for e in entries if e["kind"] == "batch_deleted")
        summary = f"Decisions {len(entries)} = Renamed {renamed} + Deleted {deleted}"
        rows = (
            "".join(
                f'<tr><td dir="auto">{esc(e["batch_name"] or "not recorded")}</td>'
                f"<td>{esc(_DECISION_LABELS4040[e['kind']])}</td>"
                f'<td dir="auto">{esc(e["detail"] or "not recorded")}</td>'
                f'<td dir="auto">{esc(e["actor"] or "not recorded")}</td>'
                f"<td>{esc(e['created_at'])}</td></tr>"
                for e in entries
            )
            or '<tr><td colspan="5">No batch-identity decision has '
            "been recorded.</td></tr>"
        )
        body = (
            print_head("Printable batch-identity decisions", "56rem")
            + f"""<p class="no-print"><a href="/">Back to batches</a>
<a href="/batch-identity-decisions.csv">Download batch-identity
decisions as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable batch-identity decisions</h1>
<p>{summary}. Median batch-identity decisions per batch: {median_text}
(the middle recorded rename/deletion decision count per batch
named in this register, each such batch weighted equally;
NIST/SEMATECH e-Handbook 1.3.5.1, no typical decision count
imposed). Median batch-identity decisions per actor across batches: {actor_median_text}
(the middle recorded batch-identity decision count per named
actor across batches, each such actor weighted equally; a
decision with no recorded actor stays outside). Each entry names the batch as recorded
now ("not recorded" once deleted, the detail still naming it), the
decision, the recorded detail, and who decided, newest first, read
now; printing it renames and deletes nothing.</p>
<table><tr><th>Batch</th><th>Decision</th>
<th>Detail (as recorded)</th><th>Decided by</th><th>When</th></tr>
{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def all_batch_identity_decisions_csv4040(self) -> str:
        """One row per recorded entry, same rows as the sheet."""
        entries = self._all_batch_identity_decisions_register4040()
        return decision_csv(
            entries,
            kind_header="decision",
            kind_labels=_DECISION_LABELS4040,
            batch_not_recorded=True,
            extra_column=(
                "median_batch_identity_decisions_per_batch",
                median_batch_identity_decisions_per_batch_text(entries),
            ),
            extra_columns=(
                (
                    "median_all_batch_identity_decisions_per_actor",
                    median_all_batch_identity_decisions_per_actor_text(entries),
                ),
            ),
        )
