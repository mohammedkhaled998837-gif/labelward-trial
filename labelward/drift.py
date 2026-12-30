"""Final label distribution drift between two batches.

The lead chooses the other batch; there is no default pairing and
no sourced drift threshold, so nothing is compared or exported
before the choice, and no pass/fail verdict is computed. Per label:
final count and share in each batch and the share change in
percentage points (other minus this). The summary is the total
variation distance: half the sum of the absolute share changes,
also in percentage points. Beside it the Jensen-Shannon
divergence in bits (log base 2, range 0..1): Lin, J. (1991),
Divergence measures based on the Shannon entropy, IEEE
Transactions on Information Theory 37(1), 145-151,
https://doi.org/10.1109/18.61115. It stays finite when a label
is absent from one batch; no threshold or verdict is computed.
Beside it the Hellinger distance (range 0..1): Hellinger, E.
(1909), Neue Begründung der Theorie quadratischer Formen von
unendlichvielen Veränderlichen, Journal für die reine und
angewandte Mathematik 136, 210-271,
https://doi.org/10.1515/crll.1909.136.210. For discrete shares
p and q it is sqrt(1 - sum sqrt(p_i * q_i)): identical
distributions give 0 and disjoint labels give 1. Beside it the
Bhattacharyya coefficient, the overlap inside that square root:
Bhattacharyya, A. (1943), On a measure of divergence between two
statistical populations defined by their probability
distributions, Bulletin of the Calcutta Mathematical Society 35,
99-109. BC = sum sqrt(p_i * q_i), range 0..1: identical
distributions give 1 and disjoint labels give 0. Beside it the
cosine similarity of the two share distributions (range 0..1):
Salton, G. & McGill, M. J. (1983), Introduction to Modern
Information Retrieval, McGraw-Hill. It is the dot product
sum(p_i * q_i) over sqrt(sum p_i^2 * sum q_i^2): identical
direction gives 1 and disjoint labels give 0. Beside it the
directed Kullback-Leibler divergence D(this || other) in bits:
Kullback, S. & Leibler, R. A. (1951), On information and
sufficiency, Annals of Mathematical Statistics 22(1), 79-86,
https://doi.org/10.1214/aoms/1177729694. It is
sum p_i * log2(p_i / q_i) over labels present in this batch
(p this batch's share, q the other batch's), so direction
matters and swapping the batches changes the value. Identical
distributions give 0; a label present here but absent from the
other batch leaves it undefined, never an invented infinity or
a smoothed value. Beside it the Morisita-Horn similarity of
the two share distributions (range 0..1): Morisita, M. (1959),
Measuring of interspecific association and similarity between
communities, Memoirs of the Faculty of Science, Kyushu
University, Series E (Biology) 3, 65-80; Horn, H. S. (1966),
Measurement of "overlap" in comparative ecological studies,
American Naturalist 100(914), 419-424. It is
2 * sum(p_i * q_i) / (sum p_i^2 + sum q_i^2): identical
distributions give 1 and disjoint labels give 0.
Beside them the Canberra distance over the
shares: Lance, G. N. & Williams, W. T. (1967), Mixed-data
classificatory programs. I. Agglomerative systems, Australian
Computer Journal 1(1), 15-20. It is
sum |p_i - q_i| / (p_i + q_i), so each label's share change is
weighed against how common the label is in the two batches
together: identical distributions give 0, a label present in
only one batch contributes 1, and disjoint labels give one per
label present. A batch with no finals leaves it undefined.
Beside them the Bray-Curtis dissimilarity over the counts
(range 0..1): Bray, J. R. & Curtis, J. T. (1957), An ordination
of the upland forest communities of southern Wisconsin,
Ecological Monographs 27(4), 325-349,
https://doi.org/10.2307/1942268. It is
sum |a_i - b_i| / (total A + total B) over the final counts,
so unlike the share measures above a difference in batch size
counts too: identical counts give 0, identical shares at
different totals give a positive value, and disjoint labels
give 1. A batch with no finals leaves it undefined.
Beside it the symmetric Jeffreys divergence in bits,
sum (p_i - q_i) * log2(p_i / q_i), equivalently
D(this || other) + D(other || this): Jeffreys, H. (1946), An
invariant form for the prior probability in estimation problems,
Proceedings of the Royal Society A 186, 453-461. Swapping the
batches does not change it. Identical distributions give 0; a
label present in either batch but absent from the other leaves
it undefined, never an invented infinity or a smoothed value.
Beside it the symmetric chi-square distance over the shares,
sum (p_i - q_i)^2 / (p_i + q_i), range 0..2: Nielsen, F. &
Nock, R. (2013), On the chi square and higher-order chi
distances for approximating f-divergences, IEEE Signal
Processing Letters 21(1), 10-13,
https://doi.org/10.1109/LSP.2013.2288355. Identical
distributions give 0, disjoint labels give 2, and a batch with
no finals leaves it undefined. Beside it the Ruzicka similarity
over the shares, sum min(p_i, q_i) / sum max(p_i, q_i), range
0..1: Ruzicka, M. (1958), Anwendung mathematisch-statisticher
Methoden in der Geobotanik (synthetische Bearbeitung von
Aufnahmen), Biologia, Bratislava 13, 647-661. Identical
distributions give 1, disjoint labels give 0, and a batch with
no finals leaves it undefined. Beside them the median absolute
share change in percentage points: the middle absolute share
change over the labels present in either batch (the mean of the
two middle values for an even count), after the NIST/SEMATECH
e-Handbook of Statistical Methods, 1.3.5.1 Measures of
Location. Identical distributions give 0, and a batch with no
finals leaves it undefined, never zero. No drift threshold is
sourced, so none is applied.
"""

import io
import math
from decimal import Decimal
from typing import TypedDict

from .balance import BalanceReport
from .csv_writer import csv_writer
from .store_common import StoreError, _csv_cell

HUNDRED = Decimal(100)


class DriftRow(TypedDict):
    """One label in both batches, with its share change."""

    label: str
    count_a: int
    share_a_percent: Decimal | None
    count_b: int
    share_b_percent: Decimal | None
    delta_count: int
    delta_percent_points: Decimal | None


class DriftReport(TypedDict):
    """Basis, both batches/totals, per-label rows, and distance."""

    basis: str
    batch_a: str
    batch_b: str
    total_a: int
    total_b: int
    rows: list[DriftRow]
    total_variation_distance_percent_points: Decimal | None
    jensen_shannon_divergence_bits: float | None
    hellinger_distance: float | None
    bhattacharyya_coefficient: float | None
    cosine_similarity: float | None
    kullback_leibler_divergence_bits: float | None
    jeffreys_divergence_bits: float | None
    morisita_horn_similarity: float | None
    canberra_distance: float | None
    bray_curtis_dissimilarity: float | None
    chi_square_distance: float | None
    ruzicka_similarity: float | None
    median_absolute_change_percent_points: Decimal | None


def _counts(report: BalanceReport) -> dict[str, int]:
    return {row["label"]: row["final_count"] for row in report["rows"]}


def _share(count: int, total: int) -> Decimal | None:
    if not total:
        return None
    return Decimal(count) * HUNDRED / Decimal(total)


def drift_report(
    name_a: str,
    report_a: BalanceReport,
    name_b: str,
    report_b: BalanceReport,
) -> DriftReport:
    """Compare two final distributions on the same basis.

    A label present in only one batch stays visible with a zero
    count on the other side. If either batch has no finals yet its
    shares, the deltas, and the distance are undefined (None),
    never zero. Different bases (final labels vs final boxes by
    label) are refused by name rather than compared.
    """
    if report_a["basis"] != report_b["basis"]:
        raise StoreError(
            f"cannot compare drift: {name_a!r} counts "
            f"{report_a['basis']} but {name_b!r} counts "
            f"{report_b['basis']}; nothing was compared or exported"
        )
    counts_a = _counts(report_a)
    counts_b = _counts(report_b)
    total_a = report_a["final_total"]
    total_b = report_b["final_total"]
    rows: list[DriftRow] = []
    absolute = Decimal(0)
    for label in sorted(set(counts_a) | set(counts_b)):
        count_a = counts_a.get(label, 0)
        count_b = counts_b.get(label, 0)
        share_a = _share(count_a, total_a)
        share_b = _share(count_b, total_b)
        delta = (
            share_b - share_a if share_a is not None and share_b is not None else None
        )
        if delta is not None:
            absolute += abs(delta)
        rows.append(
            {
                "label": label,
                "count_a": count_a,
                "share_a_percent": share_a,
                "count_b": count_b,
                "share_b_percent": share_b,
                "delta_count": count_b - count_a,
                "delta_percent_points": delta,
            }
        )
    distance = absolute / 2 if total_a and total_b else None
    median_absolute: Decimal | None = None
    if total_a and total_b and rows:
        changes = sorted(
            abs(row["delta_percent_points"])
            for row in rows
            if row["delta_percent_points"] is not None
        )
        mid_index = len(changes) // 2
        median_absolute = (
            changes[mid_index]
            if len(changes) % 2
            else (changes[mid_index - 1] + changes[mid_index]) / 2
        )
    divergence: float | None = None
    hellinger: float | None = None
    bhattacharyya: float | None = None
    cosine: float | None = None
    kullback: float | None = None
    jeffreys: float | None = None
    morisita: float | None = None
    canberra: float | None = None
    bray_curtis: float | None = None
    chi_square: float | None = None
    ruzicka: float | None = None
    if total_a and total_b:
        divergence = 0.0
        kullback = 0.0
        jeffreys = 0.0
        canberra = 0.0
        chi_square = 0.0
        coefficient = 0.0
        minimum = 0.0
        maximum = 0.0
        dot = 0.0
        squares_a = 0.0
        squares_b = 0.0
        for row in rows:
            prob_a = row["count_a"] / total_a
            prob_b = row["count_b"] / total_b
            middle = (prob_a + prob_b) / 2
            for prob in (prob_a, prob_b):
                if prob:
                    divergence += 0.5 * prob * math.log2(prob / middle)
            if prob_a:
                if kullback is not None and prob_b:
                    kullback += prob_a * math.log2(prob_a / prob_b)
                else:
                    kullback = None
            if prob_a and prob_b:
                if jeffreys is not None:
                    jeffreys += (prob_a - prob_b) * math.log2(prob_a / prob_b)
            elif prob_a or prob_b:
                jeffreys = None
            if prob_a or prob_b:
                canberra += abs(prob_a - prob_b) / (prob_a + prob_b)
                chi_square += (prob_a - prob_b) ** 2 / (prob_a + prob_b)
            coefficient += math.sqrt(prob_a * prob_b)
            minimum += min(prob_a, prob_b)
            maximum += max(prob_a, prob_b)
            dot += prob_a * prob_b
            squares_a += prob_a * prob_a
            squares_b += prob_b * prob_b
        hellinger = math.sqrt(max(0.0, 1.0 - coefficient))
        bhattacharyya = min(1.0, coefficient)
        cosine = dot / math.sqrt(squares_a * squares_b)
        morisita = 2 * dot / (squares_a + squares_b)
        ruzicka = minimum / maximum if maximum else None
        bray_curtis = sum(abs(row["count_a"] - row["count_b"]) for row in rows) / (
            total_a + total_b
        )
    return {
        "basis": report_a["basis"],
        "batch_a": name_a,
        "batch_b": name_b,
        "total_a": total_a,
        "total_b": total_b,
        "rows": rows,
        "total_variation_distance_percent_points": distance,
        "jensen_shannon_divergence_bits": divergence,
        "hellinger_distance": hellinger,
        "bhattacharyya_coefficient": bhattacharyya,
        "cosine_similarity": cosine,
        "kullback_leibler_divergence_bits": kullback,
        "jeffreys_divergence_bits": jeffreys,
        "morisita_horn_similarity": morisita,
        "canberra_distance": canberra,
        "bray_curtis_dissimilarity": bray_curtis,
        "chi_square_distance": chi_square,
        "ruzicka_similarity": ruzicka,
        "median_absolute_change_percent_points": median_absolute,
    }


def _fmt(value: Decimal | None) -> str:
    return "" if value is None else f"{value:.4f}"


def _fmt_bits(value: float | None) -> str:
    return "" if value is None else f"{value:.4f}"


def drift_csv(report: DriftReport) -> str:
    """The drift comparison as CSV, one row per label."""
    out = io.StringIO()
    writer = csv_writer(out, lineterminator="\n")
    writer.writerow(
        [
            "label",
            "basis",
            "batch_a",
            "batch_b",
            "total_a",
            "total_b",
            "count_a",
            "share_a_percent",
            "count_b",
            "share_b_percent",
            "delta_count",
            "delta_percent_points",
            "total_variation_distance_percent_points",
            "jensen_shannon_divergence_bits",
            "hellinger_distance",
            "bhattacharyya_coefficient",
            "cosine_similarity",
            "kullback_leibler_divergence_bits",
            "jeffreys_divergence_bits",
            "morisita_horn_similarity",
            "canberra_distance",
            "bray_curtis_dissimilarity",
            "chi_square_distance",
            "ruzicka_similarity",
            "median_absolute_change_percent_points",
        ]
    )
    for row in report["rows"]:
        writer.writerow(
            [
                _csv_cell(row["label"]),
                report["basis"],
                _csv_cell(report["batch_a"]),
                _csv_cell(report["batch_b"]),
                report["total_a"],
                report["total_b"],
                row["count_a"],
                _fmt(row["share_a_percent"]),
                row["count_b"],
                _fmt(row["share_b_percent"]),
                row["delta_count"],
                _fmt(row["delta_percent_points"]),
                _fmt(report["total_variation_distance_percent_points"]),
                _fmt_bits(report["jensen_shannon_divergence_bits"]),
                _fmt_bits(report["hellinger_distance"]),
                _fmt_bits(report["bhattacharyya_coefficient"]),
                _fmt_bits(report["cosine_similarity"]),
                _fmt_bits(report["kullback_leibler_divergence_bits"]),
                _fmt_bits(report["jeffreys_divergence_bits"]),
                _fmt_bits(report["morisita_horn_similarity"]),
                _fmt_bits(report["canberra_distance"]),
                _fmt_bits(report["bray_curtis_dissimilarity"]),
                _fmt_bits(report["chi_square_distance"]),
                _fmt_bits(report["ruzicka_similarity"]),
                _fmt(report["median_absolute_change_percent_points"]),
            ]
        )
    return out.getvalue()
