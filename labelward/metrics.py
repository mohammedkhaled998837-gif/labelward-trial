"""Agreement measures, implemented from their published definitions.

Scott's pi: Scott, W. A. (1955). Reliability of content analysis: The
case of nominal scale coding. Public Opinion Quarterly, 19(3), 321-325.
https://doi.org/10.1086/266577 — chance agreement from the pooled
marginals of both coders, unlike kappa's separate marginals.

Cohen's kappa: Cohen, J. (1960). A coefficient of agreement for nominal
scales. Educational and Psychological Measurement, 20(1), 37-46.
https://doi.org/10.1177/001316446002000104

Brennan-Prediger coefficient: Brennan, R. L., & Prediger, D. J. (1981).
Coefficient kappa: Some uses, misuses, and alternatives. Educational
and Psychological Measurement, 41(3), 687-699.
https://doi.org/10.1177/001316448104100307 — chance agreement is fixed
at 1/q for q possible categories instead of estimated from the
marginals, so a dominant category cannot deflate it the way kappa's
prevalence paradox does. For q=2 it is 2*po - 1.

Gwet's AC1: Gwet, K. L. (2008). Computing inter-rater reliability
and its variance in the presence of high agreement. British Journal
of Mathematical and Statistical Psychology, 61(1), 29-48.
https://doi.org/10.1348/000711006X126600 — chance agreement is
pe = sum pi_k(1-pi_k)/(q-1), with pi_k the pooled share of category
k over both coders and q the possible categories, so pe shrinks
instead of growing when one category dominates.

Krippendorff's alpha (nominal): Krippendorff, K. (2011). Computing
Krippendorff's Alpha-Reliability. University of Pennsylvania.
The coincidence-matrix formulation used here follows that guide: for each
unit with m >= 2 values, every ordered pair of distinct coders contributes
1/(m-1) to the coincidence matrix o[c][k]; with n_c the row totals and
n their sum, observed disagreement Do = (1/n) * sum_{c != k} o[c][k] and
expected disagreement De = (1/(n*(n-1))) * sum_{c != k} n_c * n_k for the
nominal metric (delta = 0 when c == k, else 1); alpha = 1 - Do/De.

A measure that cannot be computed (no paired data, or no variation so the
chance term is degenerate) returns None. Callers must show counts and say
the measure is not available; they must not print 0 or 1 in its place.
"""

from collections import Counter
from collections.abc import Iterable


def raw_agreement(
    pairs: Iterable[tuple[str | None, str | None]],
) -> tuple[int, int]:
    """(agreed, compared) for an iterable of (label_a, label_b)."""
    compared = 0
    agreed = 0
    for a, b in pairs:
        if a is None or b is None:
            continue
        compared += 1
        if a == b:
            agreed += 1
    return agreed, compared


def cohens_kappa(
    pairs: Iterable[tuple[str | None, str | None]],
) -> float | None:
    """Cohen's kappa for paired labels; None when undefined.

    Undefined when there are no complete pairs, or when expected chance
    agreement pe == 1 (both labelers used a single identical label, so
    there is no variation to correct for).
    """
    complete = [(a, b) for a, b in pairs if a is not None and b is not None]
    n = len(complete)
    if n == 0:
        return None
    agreed = sum(1 for a, b in complete if a == b)
    po = agreed / n
    counts_a = Counter(a for a, _ in complete)
    counts_b = Counter(b for _, b in complete)
    labels = set(counts_a) | set(counts_b)
    pe = sum((counts_a[label] / n) * (counts_b[label] / n) for label in labels)
    if pe >= 1.0:
        return None
    return (po - pe) / (1.0 - pe)


def scotts_pi(
    pairs: Iterable[tuple[str | None, str | None]],
) -> float | None:
    """Scott's pi for paired labels; None when undefined.

    Chance agreement uses the pooled marginals: each label's share
    is its count over both coders divided by 2n. Undefined with no
    complete pairs, or pe == 1 (a single label, no variation).
    """
    complete = [(a, b) for a, b in pairs if a is not None and b is not None]
    n = len(complete)
    if n == 0:
        return None
    po = sum(1 for a, b in complete if a == b) / n
    pooled = Counter(a for a, _ in complete) + Counter(b for _, b in complete)
    pe = sum((count / (2 * n)) ** 2 for count in pooled.values())
    if pe >= 1.0:
        return None
    return (po - pe) / (1.0 - pe)


def brennan_prediger(
    pairs: Iterable[tuple[str | None, str | None]],
    categories: int,
) -> float | None:
    """Brennan-Prediger coefficient; None when undefined.

    ``categories`` is q, the number of possible categories in the
    batch label set, including labels nobody used yet: chance
    agreement is 1/q by definition, not estimated from marginals.
    Undefined with no complete pairs, or q < 2 (a single possible
    category has no classification contrast).
    """
    complete = [(a, b) for a, b in pairs if a is not None and b is not None]
    n = len(complete)
    if n == 0 or categories < 2:
        return None
    po = sum(1 for a, b in complete if a == b) / n
    pe = 1.0 / categories
    return (po - pe) / (1.0 - pe)


def gwet_ac1(
    pairs: Iterable[tuple[str | None, str | None]],
    categories: int,
) -> float | None:
    """Gwet's AC1 for paired labels; None when undefined.

    ``categories`` is q, the number of possible categories in the
    batch label set, including labels nobody used yet (they add
    pi_k = 0 terms). Chance agreement is
    pe = sum pi_k(1-pi_k)/(q-1) with pi_k the pooled share over
    both coders; pe <= 1/q, so the denominator never vanishes.
    Undefined with no complete pairs, or q < 2. All pairs on one
    label with q >= 2 is a real 1.0 (pe = 0), where kappa is
    undefined.
    """
    complete = [(a, b) for a, b in pairs if a is not None and b is not None]
    n = len(complete)
    if n == 0 or categories < 2:
        return None
    po = sum(1 for a, b in complete if a == b) / n
    pooled = Counter(a for a, _ in complete) + Counter(b for _, b in complete)
    pe = sum(
        (count / (2 * n)) * (1.0 - count / (2 * n)) for count in pooled.values()
    ) / (categories - 1)
    return (po - pe) / (1.0 - pe)


def krippendorff_alpha_nominal(
    units: Iterable[Iterable[str | None]],
) -> float | None:
    """Krippendorff's alpha for nominal data; None when undefined.

    ``units`` is an iterable of iterables of labels, one inner iterable per
    task, holding the labels actually given (missing labels simply absent,
    or None). Units with fewer than two labels contribute nothing.
    Undefined when no unit has two labels, or when every label is the same
    (expected disagreement is zero).
    """
    coincidence: dict[tuple[str, str], float] = {}
    totals: dict[str, float] = {}
    n = 0.0
    for unit in units:
        values = [v for v in unit if v is not None]
        m = len(values)
        if m < 2:
            continue
        weight = 1.0 / (m - 1)
        for i, c in enumerate(values):
            for j, k in enumerate(values):
                if i == j:
                    continue
                coincidence[(c, k)] = coincidence.get((c, k), 0.0) + weight
                totals[c] = totals.get(c, 0.0) + weight
                n += weight
    if n == 0:
        return None
    do = sum(v for (c, k), v in coincidence.items() if c != k) / n
    de = sum(totals[c] * totals[k] for c in totals for k in totals if c != k) / (
        n * (n - 1)
    )
    if de == 0:
        return None
    return 1.0 - do / de
