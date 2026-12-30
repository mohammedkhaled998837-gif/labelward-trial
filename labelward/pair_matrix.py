"""Every labeler pair's agreement and Cohen's kappa in one matrix.

The agreement screen lists only pairs that share a finished task.
This matrix carries every pair of labelers in the batch, so a pair
that never overlapped is visible with compared 0 and its measures
undefined — never printed as 0 or 1. Kappa is Cohen (1960)
and Scott's pi is Scott (1955),
https://doi.org/10.1086/266577, pooled marginals; kappa is
https://doi.org/10.1177/001316446002000104, over current answers.
Brennan-Prediger is Brennan & Prediger (1981),
https://doi.org/10.1177/001316448104100307, chance fixed at 1/q
for the q categories in the batch label set. Gwet's AC1 is
Gwet (2008), https://doi.org/10.1348/000711006X126600, chance
sum pi_k(1-pi_k)/(q-1) from the pooled category shares.
Beside the matrix, the median kappa is the middle defined
pair kappa (the mean of the two middle values for an even
count), after the NIST/SEMATECH e-Handbook of Statistical
Methods, 1.3.5.1 Measures of Location. Pairs whose kappa is
undefined stay out of it, and with no defined kappa it is
undefined, never 0. No pass/fail band is applied.
Beside the pairs, the median raw agreement is the middle
agreed/compared value of the pairs that compared at least one
task (mean of the two middle values for an even count), each
pair weighted equally however many tasks it compared; the
median is NIST/SEMATECH e-Handbook 1.3.5.1,
https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
Pairs that never compared stay out, and with no compared pair
the median is undefined, never zero.
"""

import io
from fractions import Fraction
from itertools import combinations
from typing import TypedDict

from .csv_writer import csv_writer
from .store_common import _csv_cell
from .store_quality_agreement import PairAgreementRow
from .store_quality_types import QualityReportRow

PairMatrixRow = PairAgreementRow


class PairMatrixReport(TypedDict):
    """All labelers in the batch and every pair among them."""

    labelers: list[str]
    pairs: list[PairMatrixRow]
    median_raw_agreement: float | None
    median_kappa: float | None


def pair_matrix_report(quality: QualityReportRow) -> PairMatrixReport:
    """All pairs from the batch's labelers and current pairwise rows.

    Labelers come from the per-labeler profiles (everyone assigned
    or submitting in the batch); pairs with no shared finished task
    keep compared 0 and undefined measures.
    """
    labelers = sorted({p["name"] for p in quality["per_labeler"]})
    known = {
        frozenset((p["labeler_a"], p["labeler_b"])): p for p in quality["pairwise"]
    }
    pairs: list[PairMatrixRow] = []
    for name_a, name_b in combinations(labelers, 2):
        row = known.get(frozenset((name_a, name_b)))
        if row is None:
            pairs.append(
                {
                    "labeler_a": name_a,
                    "labeler_b": name_b,
                    "compared": 0,
                    "agreed": 0,
                    "disagreed": 0,
                    "raw_agreement": None,
                    "kappa": None,
                    "scotts_pi": None,
                    "brennan_prediger": None,
                    "gwet_ac1": None,
                }
            )
        else:
            pairs.append(
                {
                    "labeler_a": name_a,
                    "labeler_b": name_b,
                    "compared": row["compared"],
                    "agreed": row["agreed"],
                    "disagreed": row["disagreed"],
                    "raw_agreement": row["raw_agreement"],
                    "kappa": row["kappa"],
                    "scotts_pi": row["scotts_pi"],
                    "brennan_prediger": row["brennan_prediger"],
                    "gwet_ac1": row["gwet_ac1"],
                }
            )
    values = sorted(
        Fraction(row["agreed"], row["compared"]) for row in pairs if row["compared"] > 0
    )
    if not values:
        median = None
    elif len(values) % 2:
        median = float(values[len(values) // 2])
    else:
        median = float((values[len(values) // 2 - 1] + values[len(values) // 2]) / 2)
    defined = sorted(row["kappa"] for row in pairs if row["kappa"] is not None)
    median_kappa: float | None = None
    if defined:
        middle = len(defined) // 2
        if len(defined) % 2:
            median_kappa = defined[middle]
        else:
            median_kappa = (defined[middle - 1] + defined[middle]) / 2
    return {
        "labelers": labelers,
        "pairs": pairs,
        "median_raw_agreement": median,
        "median_kappa": median_kappa,
    }


def _fmt(value: float | None) -> str:
    return "undefined" if value is None else f"{value:.4f}"


def pair_matrix_csv(report: PairMatrixReport) -> str:
    """One CSV row per pair, undefined measures named as such."""
    out = io.StringIO()
    writer = csv_writer(out, lineterminator="\n")
    writer.writerow(
        [
            "labeler_a",
            "labeler_b",
            "compared",
            "agreed",
            "disagreed",
            "raw_agreement",
            "cohens_kappa",
            "scotts_pi",
            "brennan_prediger",
            "gwet_ac1",
            "median_raw_agreement",
            "median_kappa",
        ]
    )
    for row in report["pairs"]:
        writer.writerow(
            [
                _csv_cell(row["labeler_a"]),
                _csv_cell(row["labeler_b"]),
                row["compared"],
                row["agreed"],
                row["disagreed"],
                _fmt(row["raw_agreement"]),
                _fmt(row["kappa"]),
                _fmt(row["scotts_pi"]),
                _fmt(row["brennan_prediger"]),
                _fmt(row["gwet_ac1"]),
                _fmt(report["median_raw_agreement"]),
                _fmt(report["median_kappa"]),
            ]
        )
    return out.getvalue()
