"""Printable review turnaround decisions register and CSV.

Both read the same review_sla_history rows the correction,
withdrawal and restore decisions recorded, joined to the batch and the
target basis or packet reference as recorded, newest first, so the paper
register cannot disagree with the record. The turnaround sheet
prints current targets and packets only, so who corrected,
withdrew or restored one and why otherwise leaves no paper
trace.
"""

from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..median_common import median_count_text, median_of_counts, median_per_name
from ..store_common import _csv_cell
from ..store_review_sla import ReviewSlaDecisionRow3973
from .register_common import value_change_csv, value_change_decision_print_page


def median_review_sla_decisions_per_batch(
    entries: Sequence[ReviewSlaDecisionRow3973],
) -> Fraction | None:
    """Median recorded review turnaround decision count per batch
    named in the register: each such batch weighted equally
    (batch names are unique, so counting by the printed name
    counts batches); the middle count, or the mean of the two
    middle counts for an even batch count (NIST/SEMATECH
    e-Handbook of Statistical Methods, 1.3.5.1 Measures of
    Location). A batch with no recorded review turnaround
    decision is not in the register and is not invented as a
    zero, and a decision whose batch is no longer named stays
    outside rather than being gathered under an invented
    batch; with no named batch at all the median is undefined,
    never 0. No typical decision count is invented."""
    return median_of_counts(
        Counter(e["batch_name"] for e in entries if e["batch_name"]).values()
    )


def median_all_review_sla_decisions_per_actor(
    entries: Sequence[ReviewSlaDecisionRow3973],
) -> Fraction | None:
    """Median recorded review turnaround decision count per named
    actor across batches in the register: each such actor
    weighted equally; the middle count, or the mean of the two
    middle counts for an even actor count (NIST/SEMATECH
    e-Handbook of Statistical Methods, 1.3.5.1 Measures of
    Location). A decision with no recorded actor, or a blank
    one, stays outside the median, with no actor invented for
    it; an actor with no recorded decision is not invented as
    a zero; with no named actor at all the median is
    undefined, never 0. No typical decision count is
    invented."""
    return median_per_name((e["actor"] for e in entries), strip_names=True)


def median_all_review_sla_decisions_per_actor_text(
    entries: Sequence[ReviewSlaDecisionRow3973],
) -> str:
    return median_count_text(median_all_review_sla_decisions_per_actor(entries))


def median_review_sla_decisions_per_batch_text(
    entries: Sequence[ReviewSlaDecisionRow3973],
) -> str:
    return median_count_text(median_review_sla_decisions_per_batch(entries))


class ReviewSlaDecisionsPrintStore3973(Protocol):
    def list_review_sla_decision_events3973(
        self,
    ) -> list[ReviewSlaDecisionRow3973]: ...


class ReviewSlaDecisionsPrintPagesMixin3973:
    if TYPE_CHECKING:

        @property
        def store(self) -> ReviewSlaDecisionsPrintStore3973: ...

    def _review_sla_decisions_register3973(
        self,
    ) -> list[ReviewSlaDecisionRow3973]:
        return self.store.list_review_sla_decision_events3973()

    def review_sla_decisions_print_page(self) -> bytes:
        """Every recorded review turnaround decision as a clean printed
        sheet, newest first; no form. Printing it changes
        nothing."""
        entries = self._review_sla_decisions_register3973()
        median_text = median_review_sla_decisions_per_batch_text(entries)
        actor_median_text = median_all_review_sla_decisions_per_actor_text(entries)
        return value_change_decision_print_page(
            entries,
            title="Printable review turnaround decisions",
            csv_slug="review-sla/decisions",
            csv_label="Download review turnaround\ndecisions as CSV",
            empty_text="No review turnaround decision has been recorded.",
            intro=f"""Median review turnaround decisions per batch: {median_text}
(the middle recorded review turnaround decision count per batch
named in this register, each such batch weighted equally;
NIST/SEMATECH e-Handbook 1.3.5.1, no typical decision count
imposed).
Median review turnaround decisions per actor across batches: {actor_median_text}
(the middle recorded review turnaround decision count per named
actor across batches, each such actor weighted equally; a
decision with no recorded actor stays outside). Each entry names the
batch and target basis or packet as recorded; correcting one
overwrites it on the turnaround sheet, so this register keeps
the earlier value, who changed it and why. The same recorded
entries as the decisions themselves, newest first, read now;
printing it changes nothing.""",
            subject_header="Subject",
            detail_header="Target basis / packet",
            subject_key="subject",
            detail_key="detail",
            subject_dir_auto=False,
        )

    def review_sla_decisions_csv(self) -> str:
        """One row per recorded entry, same rows as the sheet."""
        entries = self._review_sla_decisions_register3973()
        return value_change_csv(
            ["subject", "detail"],
            (
                (
                    event,
                    [_csv_cell(event["subject"]), _csv_cell(event["detail"])],
                )
                for event in entries
            ),
            extra_column=(
                "median_review_sla_decisions_per_batch",
                median_review_sla_decisions_per_batch_text(entries),
            ),
            extra_columns=(
                (
                    "median_all_review_sla_decisions_per_actor",
                    median_all_review_sla_decisions_per_actor_text(entries),
                ),
            ),
        )
