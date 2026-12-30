"""Duplicate / near-duplicate tasks inside one batch.

Similarity is the Jaccard index over normalized word sets:
|words in both| / |words in either|. Words are casefolded and split
on anything that is not a letter or digit, so punctuation and case
never hide an exact copy. The threshold is the QA lead's choice;
there is no default and no sourced value. Tasks with no words
(image-only, punctuation-only) are named as not compared and never
form a pair. Gold tasks never enter: the caller passes the batch's
real items only.

The report also carries the median similarity of the listed pairs:
the middle similarity, or the mean of the two middle similarities
for an even pair count (NIST/SEMATECH e-Handbook of Statistical
Methods 1.3.5.1, Measures of Location). It is undefined when no
pair is listed, never 0, and no duplicate band is invented.
"""

import io
import re
import unicodedata
from collections.abc import Sequence
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from typing import TypedDict

from .csv_writer import csv_writer
from .store_batches_types import ItemRow
from .store_common import StoreError, _csv_cell

_WORD = re.compile(r"[^\W_]+", re.UNICODE)


class DuplicatePair(TypedDict):
    item_id_a: int
    external_id_a: str
    text_a: str
    item_id_b: int
    external_id_b: str
    text_b: str
    similarity: float
    shared_words: int
    union_words: int


class DuplicateReport(TypedDict):
    threshold: float
    threshold_text: str
    tasks_compared: int
    tasks_involved: int
    median_similarity: float | None
    not_compared: list[str]
    pairs: list[DuplicatePair]


def word_set(text: str | None) -> frozenset[str]:
    if not text:
        return frozenset()
    normalized = unicodedata.normalize("NFC", text).casefold()
    return frozenset(_WORD.findall(normalized))


_THRESHOLD_TEXT = re.compile(
    r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?"
)


def checked_threshold(value: float | str) -> tuple[Fraction, str]:
    """The chosen threshold exactly as written, never rounded.

    A float round-trip or a ``:g`` link can move the threshold
    across a pair's exact similarity, so screen, CSV, and
    print all carry the same exact decimal text.
    """
    text = value.strip() if isinstance(value, str) else repr(value)
    if len(text) > 100 or _THRESHOLD_TEXT.fullmatch(text) is None:
        raise StoreError(
            f"similarity threshold {value!r} is not a number above 0 "
            "and at most 1; choose a threshold in that range, "
            "nothing was listed or exported"
        )
    try:
        decimal = Decimal(text)
    except InvalidOperation:
        raise StoreError(
            f"similarity threshold {value!r} is not a number above 0 "
            "and at most 1; choose a threshold in that range, "
            "nothing was listed or exported"
        ) from None
    if not (0 < decimal <= 1):
        raise StoreError(
            f"similarity threshold {text} is outside (above 0, at "
            "most 1); choose a threshold in that range, nothing was "
            "listed or exported"
        )
    plain = format(decimal, "f")
    if "." in plain:
        plain = plain.rstrip("0").rstrip(".")
    return Fraction(decimal), plain


def _median_similarity(pairs: Sequence[DuplicatePair]) -> float | None:
    if not pairs:
        return None
    values = sorted(
        Fraction(pair["shared_words"], pair["union_words"]) for pair in pairs
    )
    middle = len(values) // 2
    if len(values) % 2:
        return float(values[middle])
    return float((values[middle - 1] + values[middle]) / 2)


def median_similarity_text(report: DuplicateReport) -> str:
    median = report["median_similarity"]
    if median is None:
        return "median similarity undefined (no pairs listed)"
    return f"median similarity {median:.4f}"


def duplicate_report(
    items: Sequence[ItemRow], threshold: float | str
) -> DuplicateReport:
    exact_threshold, threshold_text = checked_threshold(threshold)
    compared: list[tuple[ItemRow, frozenset[str]]] = []
    not_compared: list[str] = []
    for item in items:
        words = word_set(item["text"])
        if words:
            compared.append((item, words))
        else:
            not_compared.append(item["external_id"])
    pairs: list[DuplicatePair] = []
    involved: set[int] = set()
    for i, (item_a, words_a) in enumerate(compared):
        for item_b, words_b in compared[i + 1 :]:
            shared = len(words_a & words_b)
            if not shared:
                continue
            union = len(words_a | words_b)
            similarity = shared / union
            if Fraction(shared, union) < exact_threshold:
                continue
            pairs.append(
                {
                    "item_id_a": item_a["id"],
                    "external_id_a": item_a["external_id"],
                    "text_a": item_a["text"] or "",
                    "item_id_b": item_b["id"],
                    "external_id_b": item_b["external_id"],
                    "text_b": item_b["text"] or "",
                    "similarity": similarity,
                    "shared_words": shared,
                    "union_words": union,
                }
            )
            involved.add(item_a["id"])
            involved.add(item_b["id"])
    pairs.sort(
        key=lambda p: (
            -Fraction(p["shared_words"], p["union_words"]),
            p["external_id_a"],
            p["external_id_b"],
        )
    )
    return {
        "threshold": float(exact_threshold),
        "threshold_text": threshold_text,
        "tasks_compared": len(compared),
        "tasks_involved": len(involved),
        "median_similarity": _median_similarity(pairs),
        "not_compared": not_compared,
        "pairs": pairs,
    }


def duplicates_csv(report: DuplicateReport) -> str:
    out = io.StringIO()
    writer = csv_writer(out)
    writer.writerow(
        [
            "threshold",
            "external_id_a",
            "external_id_b",
            "similarity",
            "median_similarity",
            "shared_words",
            "union_words",
            "text_a",
            "text_b",
        ]
    )
    for pair in report["pairs"]:
        writer.writerow(
            [
                report["threshold_text"],
                _csv_cell(pair["external_id_a"]),
                _csv_cell(pair["external_id_b"]),
                f"{pair['similarity']:.4f}",
                (
                    ""
                    if report["median_similarity"] is None
                    else f"{report['median_similarity']:.4f}"
                ),
                pair["shared_words"],
                pair["union_words"],
                _csv_cell(pair["text_a"]),
                _csv_cell(pair["text_b"]),
            ]
        )
    return out.getvalue()
