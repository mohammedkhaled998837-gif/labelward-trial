"""Per-labeler quality profiles as CSV, from the same report the
quality screen and printable sheet read (store.quality), so the
export cannot disagree with them. No grade, ranking, or pay
decision is computed; a match rate with nothing compared is
undefined, never 0.
"""

import io

from .csv_writer import csv_writer
from .store_common import DETECTION_FINAL_MATCH_NOTE, _csv_cell
from .store_quality_types import QualityReportRow


def quality_profile_csv(report: QualityReportRow) -> str:
    detection = report["batch"]["task_type"] == "detection"
    out = io.StringIO()
    writer = csv_writer(out)
    writer.writerow(
        [
            "section",
            "labeler",
            "submitted",
            "pending",
            "rework",
            "cancelled",
            "matched_final",
            "compared_with_final",
            "match_rate",
            "confusion",
            "error_tasks",
        ]
    )
    sections = (
        ("original", report["per_labeler_original"]),
        ("current", report["per_labeler"]),
    )
    for section, profiles in sections:
        for p in profiles:
            if detection:
                match_rate = "undefined"
                confusion = (
                    f"{DETECTION_FINAL_MATCH_NOTE}; "
                    f"Final box sets decided: "
                    f"{report['final_box_sets_decided']}"
                )
            else:
                match_rate = (
                    f"{p['matched_final'] / p['compared_with_final']:.4f}"
                    if p["compared_with_final"]
                    else "undefined"
                )
                confusion = (
                    "; ".join(
                        f"chose {c['chose']} x{c['count']} when final was {c['final']}"
                        for c in p["confusion"]
                    )
                    or "no errors against final labels"
                )
            writer.writerow(
                [
                    section,
                    _csv_cell(p["name"]),
                    p["submitted"],
                    p["pending"],
                    p["rework"],
                    p["cancelled"],
                    p["matched_final"],
                    p["compared_with_final"],
                    match_rate,
                    _csv_cell(confusion),
                    _csv_cell(
                        "; ".join(
                            f"{e['external_id']}: chose {e['chose']}, "
                            f"final {e['final']} ({e['provenance']})"
                            for e in p["errors"]
                        )
                    ),
                ]
            )
    return out.getvalue()
