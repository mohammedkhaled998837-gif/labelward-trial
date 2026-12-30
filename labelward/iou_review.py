"""IoU disagreement review: which compared tasks need a second look.

Box agreement compares every double-labeled detection task at the
leader's threshold; this report keeps only the comparisons whose
box sets disagree (missing or extra boxes, or a named problem such
as a degenerate box) and orders them worst first, so the lead
reviews the largest disagreements before the small ones. Clean
comparisons are counted beside the queue, never silently dropped.
The disagreement share of one comparison is
(missing + extra) / (matched + missing + extra); a comparison with
only problems has no share (undefined, never 0), and the review
share of the batch is undefined when nothing was compared. The
median disagreement share of the listed rows (middle share, or
mean of the two middle shares; NIST/SEMATECH e-Handbook 1.3.5.1)
sits beside the review share; problem-only rows have no share and
stay out of the median, and with no shared row it is undefined,
never 0. The
threshold stays the leader's choice with no default and no sourced
value (docs/sources.md, COCO notes).
"""

import io
from fractions import Fraction
from typing import TypedDict

from .box_agreement import BoxAgreementReport
from .csv_writer import csv_writer
from .store_common import _csv_cell


class IouReviewRow(TypedDict):
    external_id: str
    labeler_a: str
    labeler_b: str
    matched: int
    missing: int
    extra: int
    missing_labels: list[str]
    extra_labels: list[str]
    problems: list[str]
    mean_iou: float | None
    share: float | None
    method: str


class IouReviewSummary(TypedDict):
    threshold: float
    tasks_compared: int
    needing_review: int
    clean: int
    review_share: float | None
    median_share: float | None
    matched: int
    missing: int
    extra: int
    problems: int
    rows: list[IouReviewRow]


def iou_review_summary(agreement: BoxAgreementReport) -> IouReviewSummary:
    rows: list[IouReviewRow] = []
    problems = 0
    for task in agreement["rows"]:
        match = task["match"]
        problems += len(match["problems"])
        if not (match["missing"] or match["extra"] or match["problems"]):
            continue
        matched = len(match["matched"])
        missing = len(match["missing"])
        extra = len(match["extra"])
        total = matched + missing + extra
        rows.append(
            {
                "external_id": task["external_id"],
                "labeler_a": task["labeler_a"],
                "labeler_b": task["labeler_b"],
                "matched": matched,
                "missing": missing,
                "extra": extra,
                "missing_labels": [a["label"] for a in match["missing"]],
                "extra_labels": [a["label"] for a in match["extra"]],
                "problems": list(match["problems"]),
                "mean_iou": match["mean_iou"],
                "share": (missing + extra) / total if total else None,
                "method": match["method"],
            }
        )
    # Worst first; problem-only rows (no share) after shared rows,
    # then task id so the order is stable and explainable.
    rows.sort(
        key=lambda row: (
            row["share"] is None,
            -(row["share"] or 0.0),
            row["external_id"],
            row["labeler_a"],
            row["labeler_b"],
        )
    )
    compared = agreement["tasks_compared"]
    shares = sorted(
        Fraction(
            row["missing"] + row["extra"],
            row["matched"] + row["missing"] + row["extra"],
        )
        for row in rows
        if row["share"] is not None
    )
    if shares:
        middle = len(shares) // 2
        median = (
            shares[middle]
            if len(shares) % 2
            else (shares[middle - 1] + shares[middle]) / 2
        )
        median_share: float | None = float(median)
    else:
        median_share = None
    return {
        "threshold": agreement["threshold"],
        "tasks_compared": compared,
        "needing_review": len(rows),
        "clean": compared - len(rows),
        "review_share": len(rows) / compared if compared else None,
        "median_share": median_share,
        "matched": agreement["matched"],
        "missing": agreement["missing"],
        "extra": agreement["extra"],
        "problems": problems,
        "rows": rows,
    }


def iou_review_csv(report: IouReviewSummary) -> str:
    """One CSV row per comparison needing review, worst first."""
    out = io.StringIO()
    writer = csv_writer(out)
    writer.writerow(
        [
            "task",
            "labeler_a",
            "labeler_b",
            "matched",
            "missing",
            "extra",
            "missing_labels",
            "extra_labels",
            "problems",
            "mean_iou",
            "share_percent",
            "median_share_percent",
            "threshold",
            "method",
        ]
    )
    for row in report["rows"]:
        writer.writerow(
            [
                _csv_cell(row["external_id"]),
                _csv_cell(row["labeler_a"]),
                _csv_cell(row["labeler_b"]),
                row["matched"],
                row["missing"],
                row["extra"],
                _csv_cell(";".join(row["missing_labels"])),
                _csv_cell(";".join(row["extra_labels"])),
                _csv_cell("; ".join(row["problems"])),
                f"{row['mean_iou']:.4f}" if row["mean_iou"] is not None else "",
                f"{row['share'] * 100:.1f}" if row["share"] is not None else "",
                (
                    f"{report['median_share'] * 100:.1f}"
                    if report["median_share"] is not None
                    else ""
                ),
                f"{report['threshold']:g}",
                row["method"],
            ]
        )
    return out.getvalue()
