"""Box agreement: IoU and Dice per pair, one-to-one matching of box sets.

IoU (intersection over union) of two [x, y, width, height] boxes is the
intersection area divided by the union area. Beside it, the Dice
coefficient (Dice 1945, Ecology 26(3), 297-302) is twice the
intersection area over the sum of the two box areas; it is shown for
matched pairs only and no good/bad band is invented for either
value. Beside the mean IoU, the median IoU is the middle matched-pair
IoU (the mean of the two middle values for an even pair count), as in
the NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1 Measures
of Location; with no matched pair it is undefined, never 0. Whether
two boxes count as the same box has no canonical threshold
(docs/sources.md): the QA lead chooses it, and this module takes it
as a required argument.

Matching is one-to-one within the same label, among pairs whose IoU is
at least the leader's threshold. The assignment is optimal (it
maximizes total IoU, solved exactly) when neither side has more than
12 usable boxes; above that it is greedy by descending IoU, and the
result names which method ran. Unmatched boxes on the first side are
missing, on the second side extra. Degenerate boxes (width or height
not above 0) and boxes whose coordinate system differs from the pair's
(percent vs pixels) are named in ``problems`` and never matched.
"""

from collections.abc import Sequence
from typing import TypedDict

from .csv_writer import csv_writer
from .store_common import Annotation

_OPTIMAL_LIMIT = 12


class MatchedPair(TypedDict):
    """One matched pair of boxes with their IoU."""

    label: str
    box_a: list[float]
    box_b: list[float]
    iou: float
    dice: float


class BoxTaskRow(TypedDict):
    """One double-labeled task's box matching between two labelers."""

    external_id: str
    labeler_a: str
    labeler_b: str
    match: "BoxMatch"


class BoxAgreementReport(TypedDict):
    """Batch box agreement at the leader's chosen IoU threshold."""

    threshold: float
    tasks_compared: int
    matched: int
    missing: int
    extra: int
    mean_iou: float | None
    median_iou: float | None
    mean_dice: float | None
    rows: list[BoxTaskRow]


class BoxMatch(TypedDict):
    """Matching outcome for one pair of labelers on one task."""

    method: str
    matched: list[MatchedPair]
    missing: list[Annotation]
    extra: list[Annotation]
    problems: list[str]
    mean_iou: float | None
    median_iou: float | None
    mean_dice: float | None


def median_of(values: Sequence[float]) -> float | None:
    """Middle value, or mean of the two middle values when even.

    NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1 Measures
    of Location. No values means undefined, never an invented 0.
    """
    if not values:
        return None
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2


def box_iou(a: Sequence[float], b: Sequence[float]) -> float:
    """Intersection over union of two [x, y, width, height] boxes."""
    for box in (a, b):
        if len(box) != 4 or box[2] <= 0 or box[3] <= 0:
            raise ValueError(
                f"degenerate box {list(box)!r}: width and height must "
                "be above 0 for IoU to be defined"
            )
    x1 = max(a[0], b[0])
    y1 = max(a[1], b[1])
    x2 = min(a[0] + a[2], b[0] + b[2])
    y2 = min(a[1] + a[3], b[1] + b[3])
    intersection = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    union = a[2] * a[3] + b[2] * b[3] - intersection
    return intersection / union


def box_dice(a: Sequence[float], b: Sequence[float]) -> float:
    """Dice coefficient of two boxes: 2*intersection/(area_a+area_b).

    Dice (1945); identical boxes give 1, disjoint boxes a real 0.
    """
    for box in (a, b):
        if len(box) != 4 or box[2] <= 0 or box[3] <= 0:
            raise ValueError(
                f"degenerate box {list(box)!r}: width and height must "
                "be above 0 for Dice to be defined"
            )
    x1 = max(a[0], b[0])
    y1 = max(a[1], b[1])
    x2 = min(a[0] + a[2], b[0] + b[2])
    y2 = min(a[1] + a[3], b[1] + b[3])
    intersection = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    return 2.0 * intersection / (a[2] * a[3] + b[2] * b[3])


def _usable(
    annotations: Sequence[Annotation],
    side: str,
    problems: list[str],
) -> list[Annotation]:
    kept: list[Annotation] = []
    for ann in annotations:
        bbox = ann.get("bbox")
        if not bbox:
            continue
        if len(bbox) != 4 or bbox[2] <= 0 or bbox[3] <= 0:
            problems.append(
                f"{side} box {ann['label']} {bbox} is degenerate "
                "(width/height not above 0); excluded from matching"
            )
            continue
        kept.append(ann)
    return kept


def _optimal_pairs(
    scores: dict[tuple[int, int], float], rows: int, cols: int
) -> list[tuple[int, int]]:
    """Exact max-total assignment by DP over column subsets."""
    best: dict[tuple[int, int], tuple[float, list[tuple[int, int]]]] = {
        (0, 0): (0.0, [])
    }
    for row in range(rows):
        nxt: dict[tuple[int, int], tuple[float, list[tuple[int, int]]]] = {}
        for (r, used), (total, pairs) in best.items():
            if r != row:
                continue
            candidates = [(total, pairs, used)]
            for col in range(cols):
                if used & (1 << col) or (row, col) not in scores:
                    continue
                candidates.append(
                    (
                        total + scores[(row, col)],
                        pairs + [(row, col)],
                        used | (1 << col),
                    )
                )
            for cand_total, cand_pairs, cand_used in candidates:
                key = (row + 1, cand_used)
                if key not in nxt or cand_total > nxt[key][0]:
                    nxt[key] = (cand_total, cand_pairs)
        best = nxt
    return max(best.values(), key=lambda item: item[0])[1]


def _greedy_pairs(
    scores: dict[tuple[int, int], float],
) -> list[tuple[int, int]]:
    pairs: list[tuple[int, int]] = []
    used_rows: set[int] = set()
    used_cols: set[int] = set()
    for (row, col), _score in sorted(scores.items(), key=lambda item: -item[1]):
        if row in used_rows or col in used_cols:
            continue
        used_rows.add(row)
        used_cols.add(col)
        pairs.append((row, col))
    return pairs


def match_boxes(
    annotations_a: Sequence[Annotation],
    annotations_b: Sequence[Annotation],
    threshold: float,
) -> BoxMatch:
    """Match two labelers' boxes on one task at the leader's threshold."""
    if not 0.0 < threshold <= 1.0:
        raise ValueError(f"IoU threshold {threshold!r} must be above 0 and at most 1")
    problems: list[str] = []
    side_a = _usable(annotations_a, "first", problems)
    side_b = _usable(annotations_b, "second", problems)
    coord_counts: dict[str, int] = {}
    for ann in side_a + side_b:
        coord = ann.get("coord")
        if coord:
            coord_counts[coord] = coord_counts.get(coord, 0) + 1
    if len(coord_counts) > 1:
        ranked = sorted(coord_counts.items(), key=lambda item: -item[1])
        if ranked[0][1] == ranked[1][1]:
            problems.append(
                "boxes use different coordinate systems ("
                + ", ".join(sorted(coord_counts))
                + "); percent and pixel boxes are not compared"
            )
            return {
                "method": "optimal",
                "matched": [],
                "missing": side_a,
                "extra": side_b,
                "problems": problems,
                "mean_iou": None,
                "median_iou": None,
                "mean_dice": None,
            }
        dominant = ranked[0][0]
        for side_name, side in (("first", side_a), ("second", side_b)):
            kept_side: list[Annotation] = []
            for ann in side:
                if ann.get("coord") and ann["coord"] != dominant:
                    problems.append(
                        f"{side_name} box {ann['label']} {ann.get('bbox')} "
                        f"uses {ann['coord']} coordinates beside "
                        f"{dominant} boxes; excluded from matching"
                    )
                else:
                    kept_side.append(ann)
            if side_name == "first":
                side_a = kept_side
            else:
                side_b = kept_side
    scores: dict[tuple[int, int], float] = {}
    for i, ann_a in enumerate(side_a):
        for j, ann_b in enumerate(side_b):
            if ann_a["label"] != ann_b["label"]:
                continue
            iou = box_iou(ann_a["bbox"] or [], ann_b["bbox"] or [])
            if iou >= threshold:
                scores[(i, j)] = iou
    if max(len(side_a), len(side_b)) <= _OPTIMAL_LIMIT:
        method = "optimal"
        pairs = _optimal_pairs(scores, len(side_a), len(side_b))
    else:
        method = "greedy"
        pairs = _greedy_pairs(scores)
    matched: list[MatchedPair] = [
        {
            "label": side_a[i]["label"],
            "box_a": list(side_a[i]["bbox"] or []),
            "box_b": list(side_b[j]["bbox"] or []),
            "iou": scores[(i, j)],
            "dice": box_dice(side_a[i]["bbox"] or [], side_b[j]["bbox"] or []),
        }
        for i, j in sorted(pairs)
    ]
    matched_rows = {i for i, _j in pairs}
    matched_cols = {j for _i, j in pairs}
    return {
        "method": method,
        "matched": matched,
        "missing": [a for i, a in enumerate(side_a) if i not in matched_rows],
        "extra": [b for j, b in enumerate(side_b) if j not in matched_cols],
        "problems": problems,
        "mean_iou": (
            sum(pair["iou"] for pair in matched) / len(matched) if matched else None
        ),
        "median_iou": median_of([pair["iou"] for pair in matched]),
        "mean_dice": (
            sum(pair["dice"] for pair in matched) / len(matched) if matched else None
        ),
    }


def box_agreement_csv(report: BoxAgreementReport) -> str:
    """One CSV row per matched, missing, or extra box, threshold named."""
    import io

    out = io.StringIO()
    writer = csv_writer(out)
    writer.writerow(
        [
            "task",
            "labeler_a",
            "labeler_b",
            "outcome",
            "label",
            "box_a",
            "box_b",
            "iou",
            "dice",
            "median_iou",
            "threshold",
            "method",
        ]
    )
    median_iou = report["median_iou"]
    median_text = "undefined" if median_iou is None else f"{median_iou:.4f}"
    for row in report["rows"]:
        match = row["match"]
        base = [row["external_id"], row["labeler_a"], row["labeler_b"]]
        for pair in match["matched"]:
            writer.writerow(
                base
                + [
                    "matched",
                    pair["label"],
                    pair["box_a"],
                    pair["box_b"],
                    f"{pair['iou']:.4f}",
                    f"{pair['dice']:.4f}",
                    median_text,
                    report["threshold"],
                    match["method"],
                ]
            )
        for ann in match["missing"]:
            writer.writerow(
                base
                + [
                    "missing",
                    ann["label"],
                    ann.get("bbox"),
                    "",
                    "",
                    "",
                    median_text,
                    report["threshold"],
                    match["method"],
                ]
            )
        for ann in match["extra"]:
            writer.writerow(
                base
                + [
                    "extra",
                    ann["label"],
                    "",
                    ann.get("bbox"),
                    "",
                    "",
                    median_text,
                    report["threshold"],
                    match["method"],
                ]
            )
        for problem in match["problems"]:
            writer.writerow(
                base
                + [
                    "problem",
                    problem,
                    "",
                    "",
                    "",
                    "",
                    median_text,
                    report["threshold"],
                    match["method"],
                ]
            )
    return out.getvalue()
