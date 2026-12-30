"""Final label distribution against target shares the lead enters.

There is no default target and no sourced balance: the lead writes
one ``label=percent`` line per label, the percents must sum to 100,
and only then are expected counts and deltas shown or exported.
Spread of the finals themselves is Shannon entropy (Shannon 1948,
https://doi.org/10.1002/j.1538-7305.1948.tb01338.x): H = -sum p log2 p
in bits over labels present, effective labels 2**H, and Pielou
evenness (Pielou 1966, The measurement of diversity in different
types of biological collections, Journal of Theoretical Biology
13, 131-144), the normalized entropy H/log2(k), observed entropy
as a share of the maximum for the labels present; undefined with
no finals and with one label present. Simpson diversity (Simpson 1949,
https://doi.org/10.1038/163688a0) is reported as Gini-Simpson
1 - sum p**2 over labels present, with inverse Simpson
1 / sum p**2 beside it. Brillouin diversity (Brillouin 1956;
Magurran, Measuring Biological Diversity, 2004) treats the finals
as the whole finite collection: (log2(N!) - sum log2(ni!)) / N in
bits over labels present. Margalef richness (Margalef 1958,
Information theory in ecology, General Systems 3, 36-71) is
(S - 1) / ln(N) over labels present, richness scaled by the log
of the final total; undefined with no finals and at N = 1.
Menhinick richness (Menhinick 1964, A comparison of some
species-individuals diversity indices applied to samples of field
insects, Ecology 45, 859-861, https://doi.org/10.2307/1934933) is
S / sqrt(N) over labels present, richness scaled by the square root
of the final total; undefined with no finals. The
bias-corrected Chao1 richness estimate (Chao 1984,
Nonparametric estimation of the number of classes in a
population, Scandinavian Journal of Statistics 11, 265-270)
is S + f1(f1-1)/(2(f2+1)), S labels present, f1 labels with
one final and f2 labels with two, estimating how many
labels the finals may not have shown yet; undefined with
no finals. Fisher's alpha (Fisher, Corbet and Williams 1943,
The relation between the number of species and the number of
individuals in a random sample of an animal population,
Journal of Animal Ecology 12, 42-58,
https://doi.org/10.2307/1411) is the alpha solving
S = alpha ln(1 + N/alpha), S labels present and N the final
total, the log-series diversity of the finals; undefined
with no finals and when every final is its own label
(S = N), where no finite alpha solves it. Good's sample
coverage estimate (Good 1953, The population frequencies
of species and the estimation of population parameters,
Biometrika 40, 237-264) is 1 - f1/N, f1 labels with one
final and N the final total, estimating the share of the
next final expected to carry a label already seen;
undefined with no finals. Berger-Parker dominance (Berger and Parker 1970, Diversity of
planktonic foraminifera in deep-sea sediments, Science 168,
1345-1347, https://doi.org/10.1126/science.168.3937.1345) is
the largest final count divided by the final total, the share
held by the commonest label; undefined with no finals.
McIntosh evenness (McIntosh 1967, An index of diversity and
the relation of certain concepts to diversity, Ecology 48,
392-404) is (N - sqrt(sum ni^2)) / (N - N/sqrt(S)), S labels
present and N the final total, how evenly the finals spread
over the labels present; undefined with no finals and with
one label present, where the denominator is 0.
Simpson evenness (Simpson 1949,
https://doi.org/10.1038/163688a0; Magurran, Measuring
Biological Diversity, 2004) is inverse Simpson over the
labels present, (1 / sum p^2) / S, the effective label
count as a share of the labels present; undefined with
no finals, and a real 1 with one label present. Heip
evenness (Heip 1974, Journal of the Marine Biological
Association of the United Kingdom 54, 555-557,
https://doi.org/10.1017/S0025315400022736) is
(effective labels - 1) / (S - 1) over the labels
present, the Shannon effective count rescaled between
one label and all S; undefined with no finals and with
one label present, where the denominator is 0. Buzas-Gibson
evenness (Buzas and Gibson 1969, Science 163, 72-75) is
effective labels / S over the labels present, the Shannon
effective count as a share of the labels present;
undefined with no finals, and a real 1 with one label
present. No balanced/unbalanced band is sourced, so none applies.
"""

import io
import math
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from typing import TypedDict

from .csv_writer import csv_writer
from .store_common import StoreError, _csv_cell
from .store_quality_types import QualityReportRow
from .store_wages_money import exact_decimal_text, exact_sum

HUNDRED = Decimal(100)


class BalanceRow(TypedDict):
    """One label: final count/share and, if entered, its target."""

    label: str
    final_count: int
    final_share_percent: Decimal
    target_percent: Decimal | None
    expected_count: Decimal | None
    delta_count: Decimal | None
    delta_percent_points: Decimal | None


class BalanceReport(TypedDict):
    """Distribution basis, total, and per-label rows."""

    basis: str
    final_total: int
    targets_entered: bool
    rows: list[BalanceRow]
    labels_present: int
    entropy_bits: float | None
    effective_labels: float | None
    normalized_entropy: float | None
    simpson_diversity: float | None
    inverse_simpson: float | None
    brillouin_diversity: float | None
    margalef_richness: float | None
    menhinick_richness: float | None
    chao1_richness: float | None
    fisher_alpha: float | None
    good_coverage: float | None
    berger_parker_dominance: float | None
    mcintosh_evenness: float | None
    simpson_evenness: float | None
    heip_evenness: float | None
    buzas_gibson_evenness: float | None
    median_final_share_percent: float | None


def parse_targets(text: str | None) -> dict[str, Decimal] | None:
    """The lead's target percents, or a named refusal.

    Absence is not an error: the screen shows the distribution and
    asks. A malformed line, a repeated label, a percent outside
    0..100, or a sum other than 100 is refused by name.
    """
    if text is None or not text.strip():
        return None
    targets: dict[str, Decimal] = {}
    for line in text.splitlines():
        if not line.strip():
            continue
        label, sep, value = line.partition("=")
        label = label.strip()
        if not sep or not label:
            raise StoreError(
                f"target line {line!r} is not label=percent; "
                "nothing was compared or exported"
            )
        if label in targets:
            raise StoreError(
                f"target for {label!r} is written twice; "
                "nothing was compared or exported"
            )
        try:
            percent = Decimal(value.strip())
        except InvalidOperation:
            raise StoreError(
                f"target percent for {label!r} is {value.strip()!r}, "
                "not a number; nothing was compared or exported"
            ) from None
        if not percent.is_finite() or percent < 0 or percent > HUNDRED:
            raise StoreError(
                f"target percent for {label!r} is {percent}, outside "
                "0 to 100; nothing was compared or exported"
            )
        targets[label] = percent
    # Exact sum: the default Decimal context holds 28 digits, so a
    # typed sum of 100.000...01 would round to 100 and be accepted.
    total = exact_sum(targets.values())
    if total != HUNDRED:
        raise StoreError(
            f"target percents sum to {total}, not 100; nothing was compared or exported"
        )
    return targets


def balance_report(
    quality: QualityReportRow, targets: dict[str, Decimal] | None
) -> BalanceReport:
    """Final counts/shares, compared only if targets were entered.

    Classification batches count final labels; detection batches
    count final boxes by label, and the basis is named either way.
    A final label with no target line, and a target label with no
    finals, both stay visible rather than being dropped.
    """
    if quality["per_label_final"] is not None:
        counts = dict(quality["per_label_final"])
        basis = "final labels"
    else:
        counts = dict(quality["final_box_counts_by_label"] or {})
        basis = "final boxes by label"
    total = sum(counts.values())
    labels = sorted(set(counts) | set(targets or {}))
    rows: list[BalanceRow] = []
    for label in labels:
        count = counts.get(label, 0)
        share = Decimal(count) * HUNDRED / Decimal(total) if total else Decimal(0)
        target = targets.get(label) if targets is not None else None
        expected = target * Decimal(total) / HUNDRED if target is not None else None
        rows.append(
            {
                "label": label,
                "final_count": count,
                "final_share_percent": share,
                "target_percent": target,
                "expected_count": expected,
                "delta_count": (
                    Decimal(count) - expected if expected is not None else None
                ),
                "delta_percent_points": (
                    share - target if target is not None else None
                ),
            }
        )
    present = [count for count in counts.values() if count > 0]
    entropy = effective = normalized = simpson = inverse = brillouin = margalef = (
        menhinick
    ) = chao1 = fisher = coverage = berger_parker = mcintosh = simpson_evenness = (
        heip
    ) = buzas_gibson = median_share = None
    if total:
        entropy = -sum((count / total) * math.log2(count / total) for count in present)
        if entropy == 0:
            entropy = 0.0
        effective = 2.0**entropy
        buzas_gibson = effective / len(present)
        if len(present) > 1:
            normalized = entropy / math.log2(len(present))
            heip = (effective - 1) / (len(present) - 1)
        squared = sum((count / total) ** 2 for count in present)
        simpson = 1.0 - squared
        inverse = 1.0 / squared
        simpson_evenness = inverse / len(present)
        # lgamma keeps log-factorials finite for large counts.
        brillouin = (
            math.lgamma(total + 1) - sum(math.lgamma(count + 1) for count in present)
        ) / (total * math.log(2))
        if brillouin == 0:
            brillouin = 0.0
        if total > 1:
            margalef = (len(present) - 1) / math.log(total)
        menhinick = len(present) / math.sqrt(total)
        singletons = sum(1 for count in present if count == 1)
        doubletons = sum(1 for count in present if count == 2)
        chao1 = len(present) + singletons * (singletons - 1) / (2 * (doubletons + 1))
        coverage = 1.0 - singletons / total
        if len(present) < total:
            # alpha ln(1 + N/alpha) rises from 0 toward N, so a
            # finite root exists exactly when S < N; bisect it.
            low, high = 0.0, 1.0
            while high * math.log1p(total / high) < len(present):
                high *= 2
            for _ in range(100):
                mid = (low + high) / 2
                if mid * math.log1p(total / mid) < len(present):
                    low = mid
                else:
                    high = mid
            fisher = (low + high) / 2
        berger_parker = max(present) / total
        shares = sorted(Fraction(count * 100, total) for count in present)
        middle = len(shares) // 2
        median_share = float(
            shares[middle]
            if len(shares) % 2
            else (shares[middle - 1] + shares[middle]) / 2
        )
        if len(present) > 1:
            mcintosh = (total - math.sqrt(sum(c * c for c in present))) / (
                total - total / math.sqrt(len(present))
            )
    return {
        "basis": basis,
        "final_total": total,
        "targets_entered": targets is not None,
        "rows": rows,
        "labels_present": len(present),
        "entropy_bits": entropy,
        "effective_labels": effective,
        "normalized_entropy": normalized,
        "simpson_diversity": simpson,
        "inverse_simpson": inverse,
        "brillouin_diversity": brillouin,
        "margalef_richness": margalef,
        "menhinick_richness": menhinick,
        "chao1_richness": chao1,
        "fisher_alpha": fisher,
        "good_coverage": coverage,
        "berger_parker_dominance": berger_parker,
        "mcintosh_evenness": mcintosh,
        "simpson_evenness": simpson_evenness,
        "heip_evenness": heip,
        "buzas_gibson_evenness": buzas_gibson,
        "median_final_share_percent": median_share,
    }


def _fmt_float(value: float | None) -> str:
    return "undefined" if value is None else f"{value:.4f}"


def _fmt(value: Decimal | None, signed: bool = False) -> str:
    if value is None:
        return ""
    text = f"{value:.4f}"
    if signed and value > 0:
        return "+" + text
    return text


def balance_csv(report: BalanceReport) -> str:
    """The comparison as CSV; refuses without entered targets."""
    if not report["targets_entered"]:
        raise StoreError(
            "enter target shares first (label=percent lines summing "
            "to 100); there is no default and nothing was exported"
        )
    out = io.StringIO()
    writer = csv_writer(out, lineterminator="\n")
    writer.writerow(
        [
            "label",
            "basis",
            "final_total",
            "final_count",
            "final_share_percent",
            "target_percent",
            "expected_count",
            "delta_count",
            "delta_percent_points",
            "labels_present",
            "entropy_bits",
            "effective_labels",
            "normalized_entropy",
            "simpson_diversity",
            "inverse_simpson",
            "brillouin_diversity",
            "margalef_richness",
            "menhinick_richness",
            "chao1_richness",
            "fisher_alpha",
            "good_coverage",
            "berger_parker_dominance",
            "mcintosh_evenness",
            "simpson_evenness",
            "heip_evenness",
            "buzas_gibson_evenness",
            "median_final_share_percent",
        ]
    )
    for row in report["rows"]:
        writer.writerow(
            [
                _csv_cell(row["label"]),
                report["basis"],
                report["final_total"],
                row["final_count"],
                _fmt(row["final_share_percent"]),
                exact_decimal_text(row["target_percent"])
                if row["target_percent"] is not None
                else "",
                _fmt(row["expected_count"]),
                _fmt(row["delta_count"]),
                _fmt(row["delta_percent_points"]),
                report["labels_present"],
                _fmt_float(report["entropy_bits"]),
                _fmt_float(report["effective_labels"]),
                _fmt_float(report["normalized_entropy"]),
                _fmt_float(report["simpson_diversity"]),
                _fmt_float(report["inverse_simpson"]),
                _fmt_float(report["brillouin_diversity"]),
                _fmt_float(report["margalef_richness"]),
                _fmt_float(report["menhinick_richness"]),
                _fmt_float(report["chao1_richness"]),
                _fmt_float(report["fisher_alpha"]),
                _fmt_float(report["good_coverage"]),
                _fmt_float(report["berger_parker_dominance"]),
                _fmt_float(report["mcintosh_evenness"]),
                _fmt_float(report["simpson_evenness"]),
                _fmt_float(report["heip_evenness"]),
                _fmt_float(report["buzas_gibson_evenness"]),
                _fmt_float(report["median_final_share_percent"]),
            ]
        )
    return out.getvalue()
