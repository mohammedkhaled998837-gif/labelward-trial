"""Printable calibration decisions register and CSV.

Both read the same calibration history rows the correction,
withdrawal and restore decisions recorded, joined to the entry's
batch, session and task as recorded, newest first, so the paper
register cannot disagree with the record. The calibration sheet
prints current entries only, so who corrected, withdrew or
restored an entry and why otherwise leave no paper trace.
"""

from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..median_common import median_count_text, median_of_counts, median_per_name
from ..store_calibration import CalibrationDecisionRow3957
from ..store_common import _csv_cell
from .register_common import value_change_csv, value_change_decision_print_page


def median_calibration_decisions_per_batch(
    entries: Sequence[CalibrationDecisionRow3957],
) -> Fraction | None:
    """Median recorded calibration decision count per batch
    named in the register: each such batch weighted equally
    (batch names are unique, so counting by the printed name
    counts batches); the middle count, or the mean of the two
    middle counts for an even batch count (NIST/SEMATECH
    e-Handbook of Statistical Methods, 1.3.5.1 Measures of
    Location). A batch with no recorded calibration decision
    is not in the register and is not invented as a zero; with
    no decision at all the median is undefined, never 0. No
    typical decision count is invented."""
    return median_of_counts(Counter(e["batch_name"] for e in entries).values())


def median_calibration_decisions_per_batch_text(
    entries: Sequence[CalibrationDecisionRow3957],
) -> str:
    return median_count_text(median_calibration_decisions_per_batch(entries))


def median_all_calibration_decisions_per_actor(
    entries: Sequence[CalibrationDecisionRow3957],
) -> Fraction | None:
    """Median recorded calibration decision count per named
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


def median_all_calibration_decisions_per_actor_text(
    entries: Sequence[CalibrationDecisionRow3957],
) -> str:
    return median_count_text(median_all_calibration_decisions_per_actor(entries))


class CalibrationDecisionsPrintStore3957(Protocol):
    def list_calibration_decision_events3957(
        self,
    ) -> list[CalibrationDecisionRow3957]: ...


class CalibrationDecisionsPrintPagesMixin3957:
    if TYPE_CHECKING:

        @property
        def store(self) -> CalibrationDecisionsPrintStore3957: ...

    def _calibration_decisions_register3957(
        self,
    ) -> list[CalibrationDecisionRow3957]:
        return self.store.list_calibration_decision_events3957()

    def calibration_decisions_print_page(self) -> bytes:
        """Every recorded calibration decision as a clean printed
        sheet, newest first; no form. Printing it changes
        nothing."""
        entries = self._calibration_decisions_register3957()
        median_text = median_calibration_decisions_per_batch_text(entries)
        actor_median_text = median_all_calibration_decisions_per_actor_text(entries)
        return value_change_decision_print_page(
            entries,
            title="Printable calibration decisions",
            csv_slug="calibration/decisions",
            csv_label="Download calibration\ndecisions as CSV",
            empty_text="No calibration decision has been recorded.",
            intro=f"""Median calibration decisions per batch: {median_text}
(the middle recorded calibration decision count per batch named
in this register, each such batch weighted equally;
NIST/SEMATECH e-Handbook 1.3.5.1, no typical decision count
imposed).
Median calibration decisions per actor across batches: {actor_median_text}
(the middle recorded calibration decision count per named
actor across batches, each such actor weighted equally; a
decision with no recorded actor stays outside). Each entry names the
batch, session and task as recorded; correcting an entry
overwrites it on the calibration sheet, so this register keeps
the earlier value, who changed it and why. The same recorded
entries as the decisions themselves, newest first, read now;
printing it changes nothing.""",
            subject_header="Session",
            detail_header="Task",
            subject_key="session_ref",
            detail_key="external_id",
            subject_dir_auto=True,
        )

    def calibration_decisions_csv(self) -> str:
        """One row per recorded entry, same rows as the sheet."""
        entries = self._calibration_decisions_register3957()
        return value_change_csv(
            ["session", "task"],
            (
                (
                    event,
                    [_csv_cell(event["session_ref"]), _csv_cell(event["external_id"])],
                )
                for event in entries
            ),
            extra_column=(
                "median_calibration_decisions_per_batch",
                median_calibration_decisions_per_batch_text(entries),
            ),
            extra_columns=(
                (
                    "median_all_calibration_decisions_per_actor",
                    median_all_calibration_decisions_per_actor_text(entries),
                ),
            ),
        )
