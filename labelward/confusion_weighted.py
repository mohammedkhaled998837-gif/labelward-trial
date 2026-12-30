"""Support-weighted mean of per-label values.

Each value is weighted by its label's support (final count), the
prevalence view beside the equal-label macro mean. Undefined
(None) when nothing is compared or any weighted value is
undefined, never a silent 0 for that label.
"""

from .confusion_types import ConfusionLabelRow


def support_weighted(pairs: list[tuple[int, float | None]], total: int) -> float | None:
    weighted = 0.0
    for support, value in pairs:
        if value is None:
            return None
        weighted += support * value
    return weighted / total if total else None


def mean_or_none(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def median_or_none(values: list[float]) -> float | None:
    """Middle value, or mean of the two middle values when even.

    NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
    Measures of Location. No values means undefined, never 0.
    """
    if not values:
        return None
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2


def weighted_label_values(
    supported: list[ConfusionLabelRow], total: int
) -> tuple[float | None, float | None, float | None, float | None, float | None]:
    """Weighted precision, specificity, NPV, Youden's J, markedness."""
    return (
        support_weighted(
            [(per["support"], per["precision"]) for per in supported], total
        ),
        support_weighted(
            [(per["support"], per["specificity"]) for per in supported], total
        ),
        support_weighted(
            [(per["support"], per["negative_predictive_value"]) for per in supported],
            total,
        ),
        support_weighted(
            [(per["support"], per["youden_j"]) for per in supported], total
        ),
        support_weighted(
            [(per["support"], per["markedness"]) for per in supported], total
        ),
    )
