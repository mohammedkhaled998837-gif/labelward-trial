"""Text span agreement: exact and partial matching between labelers.

The rule is stated in README section 3 and repeated here so the code
and the screen cannot drift apart:

- A span is (label, start, end) with 0 <= start <= end.
- Exact match: same label, same start, same end, one-to-one
  (duplicates need duplicates).
- Partial match: remaining spans with the same label and overlapping
  ranges, matched one-to-one greedily by largest overlap, ties broken
  by coordinates so the result is deterministic. Credit for a partial
  pair is overlap/union of the two ranges. There is no threshold for
  the program or the leader to choose: an overlapping same-label pair
  earns credit between 0 and 1, anything else does not match.
  Different-label spans never match, even at identical offsets.
  Zero-length spans match only exactly (overlap 0 earns no credit).
- Pair exact rate = 2*exact/(spans_a + spans_b); exact Jaccard =
  exact/(spans_a + spans_b - exact), the plain overlap of the two
  exact-span sets (Jaccard index, as in scikit-learn's
  jaccard_score); credited rate =
  2*(exact + partial credit)/(spans_a + spans_b). Per labeler
  credited share = (exact + partial credit)/own spans over their
  pairs. Counts always travel beside the rates; no pass/fail band.
- Median credited rate = the middle pair credited rate (mean of
  the two middle rates for an even pair count; NIST/SEMATECH
  e-Handbook 1.3.5.1), each pair weighted equally; undefined when
  no pair was compared, never zero.
"""

from collections import Counter
from collections.abc import Mapping, Sequence
from typing import TypedDict

Span = tuple[str, int, int]
Comparison = tuple[str, Sequence[Span], str, Sequence[Span]]


def span_offsets(extra: Mapping[str, object]) -> tuple[int, int] | None:
    """A span annotation's (start, end) offsets from its extra fields,
    or None when either offset is missing or not a plain integer
    (a boolean is not an offset). Range checks stay with the caller:
    import keeps out-of-range offsets for its own refusal, while the
    agreement and review readers keep only 0 <= start <= end."""
    start, end = extra.get("start"), extra.get("end")
    if (
        isinstance(start, int)
        and not isinstance(start, bool)
        and isinstance(end, int)
        and not isinstance(end, bool)
    ):
        return (start, end)
    return None


class SpanPairRow(TypedDict):
    """One labeler pair's span agreement over their shared tasks."""

    labeler_a: str
    labeler_b: str
    tasks: int
    spans_a: int
    spans_b: int
    exact: int
    partial_pairs: int
    partial_credit: float
    unmatched_a: int
    unmatched_b: int
    exact_rate: float | None
    exact_jaccard: float | None
    credited_rate: float | None


class SpanLabelerRow(TypedDict):
    """One labeler's span totals over every pair they took part in."""

    name: str
    spans: int
    exact: int
    partial_pairs: int
    partial_credit: float
    unmatched: int
    credited_share: float | None


class SpanAgreementRow(TypedDict):
    """Span agreement for one answer set (original or current)."""

    tasks_compared: int
    median_credited_rate: float | None
    pairs: list[SpanPairRow]
    per_labeler: list[SpanLabelerRow]


class _PairBuilder(TypedDict):
    tasks: int
    spans_a: int
    spans_b: int
    exact: int
    partial_pairs: int
    partial_credit: float
    unmatched_a: int
    unmatched_b: int


def _match_task(
    spans_a: Sequence[Span], spans_b: Sequence[Span]
) -> tuple[int, int, float, int, int]:
    """Exact count, partial pairs, credit, unmatched A, unmatched B."""
    remaining_b = Counter(spans_b)
    exact = 0
    left_a: list[Span] = []
    for span in spans_a:
        if remaining_b[span] > 0:
            remaining_b[span] -= 1
            exact += 1
        else:
            left_a.append(span)
    left_b = list(remaining_b.elements())
    candidates: list[tuple[int, Span, Span]] = []
    for span_a in left_a:
        for span_b in left_b:
            if span_a[0] != span_b[0]:
                continue
            overlap = min(span_a[2], span_b[2]) - max(span_a[1], span_b[1])
            if overlap > 0:
                candidates.append((overlap, span_a, span_b))
    candidates.sort(key=lambda c: (-c[0], c[1], c[2]))
    used_a: Counter[Span] = Counter()
    used_b: Counter[Span] = Counter()
    left_a_count = Counter(left_a)
    left_b_count = Counter(left_b)
    partial_pairs = 0
    credit = 0.0
    for overlap, span_a, span_b in candidates:
        if used_a[span_a] >= left_a_count[span_a]:
            continue
        if used_b[span_b] >= left_b_count[span_b]:
            continue
        used_a[span_a] += 1
        used_b[span_b] += 1
        union = max(span_a[2], span_b[2]) - min(span_a[1], span_b[1])
        credit += overlap / union
        partial_pairs += 1
    unmatched_a = len(left_a) - partial_pairs
    unmatched_b = len(left_b) - partial_pairs
    return exact, partial_pairs, credit, unmatched_a, unmatched_b


def span_agreement(comparisons: Sequence[Comparison]) -> SpanAgreementRow:
    """Aggregate per-task span comparisons into pair/labeler rows.

    A task counts as compared only when at least one side carries a
    span; a pair row exists only for pairs with such a task.
    """
    builders: dict[tuple[str, str], _PairBuilder] = {}
    tasks_compared = 0
    for name_a, spans_a, name_b, spans_b in comparisons:
        if not spans_a and not spans_b:
            continue
        tasks_compared += 1
        if name_b < name_a:
            name_a, spans_a, name_b, spans_b = name_b, spans_b, name_a, spans_a
        builder = builders.setdefault(
            (name_a, name_b),
            {
                "tasks": 0,
                "spans_a": 0,
                "spans_b": 0,
                "exact": 0,
                "partial_pairs": 0,
                "partial_credit": 0.0,
                "unmatched_a": 0,
                "unmatched_b": 0,
            },
        )
        exact, partial_pairs, credit, unmatched_a, unmatched_b = _match_task(
            spans_a, spans_b
        )
        builder["tasks"] += 1
        builder["spans_a"] += len(spans_a)
        builder["spans_b"] += len(spans_b)
        builder["exact"] += exact
        builder["partial_pairs"] += partial_pairs
        builder["partial_credit"] += credit
        builder["unmatched_a"] += unmatched_a
        builder["unmatched_b"] += unmatched_b
    pairs: list[SpanPairRow] = []
    per_labeler: dict[str, SpanLabelerRow] = {}
    for (name_a, name_b), b in sorted(builders.items()):
        total = b["spans_a"] + b["spans_b"]
        pairs.append(
            {
                "labeler_a": name_a,
                "labeler_b": name_b,
                "tasks": b["tasks"],
                "spans_a": b["spans_a"],
                "spans_b": b["spans_b"],
                "exact": b["exact"],
                "partial_pairs": b["partial_pairs"],
                "partial_credit": b["partial_credit"],
                "unmatched_a": b["unmatched_a"],
                "unmatched_b": b["unmatched_b"],
                "exact_rate": 2 * b["exact"] / total if total else None,
                "exact_jaccard": (
                    b["exact"] / (total - b["exact"]) if total - b["exact"] else None
                ),
                "credited_rate": (
                    2 * (b["exact"] + b["partial_credit"]) / total if total else None
                ),
            }
        )
        for name, spans, unmatched in (
            (name_a, b["spans_a"], b["unmatched_a"]),
            (name_b, b["spans_b"], b["unmatched_b"]),
        ):
            row = per_labeler.setdefault(
                name,
                {
                    "name": name,
                    "spans": 0,
                    "exact": 0,
                    "partial_pairs": 0,
                    "partial_credit": 0.0,
                    "unmatched": 0,
                    "credited_share": None,
                },
            )
            row["spans"] += spans
            row["exact"] += b["exact"]
            row["partial_pairs"] += b["partial_pairs"]
            row["partial_credit"] += b["partial_credit"]
            row["unmatched"] += unmatched
    labelers = [per_labeler[name] for name in sorted(per_labeler)]
    for row in labelers:
        if row["spans"]:
            row["credited_share"] = (row["exact"] + row["partial_credit"]) / row[
                "spans"
            ]
    rates = sorted(
        pair["credited_rate"] for pair in pairs if pair["credited_rate"] is not None
    )
    median_credited_rate: float | None = None
    if rates:
        middle = len(rates) // 2
        median_credited_rate = (
            rates[middle] if len(rates) % 2 else (rates[middle - 1] + rates[middle]) / 2
        )
    return {
        "tasks_compared": tasks_compared,
        "median_credited_rate": median_credited_rate,
        "pairs": pairs,
        "per_labeler": labelers,
    }
