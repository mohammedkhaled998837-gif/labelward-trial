"""Error-cause counts by ISO week, from adjudications.

Hand-calculated first (sheet 2968): 6 tasks, Sara and Omar double.
T1 Sara neutral / Omar negative, adjudicated negative on
2026-12-21 (Mon, ISO 2026-W52): Sara error, cause sarcasm missed.
T2 Sara neutral / Omar positive, adjudicated positive on
2026-12-23 (2026-W52): Sara error, cause neutral overuse.
T3 Sara neutral / Omar negative, adjudicated negative on
2026-12-28 (Mon, ISO 2026-W53): Sara error, sarcasm missed again.
T4 Sara positive / Omar neutral, adjudicated positive on
2027-01-04 (Mon, ISO 2027-W01): Omar error, no cause recorded,
so uncategorised, named.
T5 both positive, agreed: no error. T6 disagreement left
unadjudicated: no final, not counted.
Trend: 2026-W52 total 2 (sarcasm 1, neutral overuse 1);
2026-W53 total 1 (sarcasm 1); 2027-W01 total 1 (uncategorised 1).
Total errors 4, uncategorised 1. Adjudication dates are seeded on
the recorded rows to stand for the days the lead adjudicated.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from labelward.store_common import StoreError
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral"]
# ext -> (Sara, Omar, final or None, adjudication date or None)
TASKS = {
    "T1": ("neutral", "negative", "negative", "2026-12-21"),
    "T2": ("neutral", "positive", "positive", "2026-12-23"),
    "T3": ("neutral", "negative", "negative", "2026-12-28"),
    "T4": ("positive", "neutral", "positive", "2027-01-04"),
    "T5": ("positive", "positive", None, None),
    "T6": ("negative", "neutral", None, None),
}


class ErrorTrendTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        sara, _ = self.store.add_labeler("Sara")
        omar, _ = self.store.add_labeler("Omar")
        self.sara_id = sara["id"]
        lines = ["id,text"] + [f"{ext},message {ext}" for ext in TASKS]
        result = parse_csv("\n".join(lines) + "\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "trend-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        self.store.assign_batch(batch_id, [sara["id"], omar["id"]], 6)
        by_key = {}
        for labeler in (sara, omar):
            for a in self.store.assignments_for_labeler(labeler["id"]):
                by_key[(a["external_id"], labeler["name"])] = a
        items = {i["external_id"]: i for i in self.store.list_items(batch_id)}
        for ext, (sara_label, omar_label, final, when) in TASKS.items():
            for name, label in (("Sara", sara_label), ("Omar", omar_label)):
                self.store.submit(
                    by_key[(ext, name)]["id"],
                    [{"label": label, "bbox": None, "coord": None}],
                )
            if final is not None and when is not None:
                self.store.adjudicate(
                    items[ext]["id"],
                    [{"label": final, "bbox": None, "coord": None}],
                    "lead decision",
                    "QA lead",
                )
                with self.store.db:
                    self.store.db.execute(
                        "UPDATE adjudications SET created_at = ? WHERE item_id = ?",
                        (f"{when}T09:00:00+00:00", items[ext]["id"]),
                    )
        sarcasm = self.store.add_cause_category("sarcasm missed", "QA lead")
        overuse = self.store.add_cause_category("neutral overuse", "QA lead")
        self.store.set_pattern_cause(
            self.sara_id, "neutral", "negative", None, sarcasm["id"], "QA lead"
        )
        self.store.set_pattern_cause(
            self.sara_id, "neutral", "positive", None, overuse["id"], "QA lead"
        )

    def tearDown(self) -> None:
        self.day.close()

    def test_weekly_counts_screen_and_csv(self) -> None:
        day, batch_id, store = self.day, self.batch_id, self.store
        _, batch_page = day.get(f"/batch/{batch_id}")
        self.assertIn(f"/batch/{batch_id}/error-trend", batch_page)

        report = store.error_cause_trend(batch_id)
        self.assertEqual(report["total_errors"], 4)
        self.assertEqual(report["uncategorised"], 1)
        weeks = {w["week"]: w for w in report["weeks"]}
        self.assertEqual(
            [w["week"] for w in report["weeks"]],
            ["2026-W52", "2026-W53", "2027-W01"],
        )
        self.assertEqual(weeks["2026-W52"]["week_start"], "2026-12-21")
        self.assertEqual(weeks["2026-W52"]["total"], 2)
        self.assertEqual(
            {c["cause"]: c["count"] for c in weeks["2026-W52"]["causes"]},
            {"sarcasm missed": 1, "neutral overuse": 1},
        )
        self.assertEqual(weeks["2026-W53"]["week_start"], "2026-12-28")
        self.assertEqual(
            {c["cause"]: c["count"] for c in weeks["2026-W53"]["causes"]},
            {"sarcasm missed": 1},
        )
        self.assertEqual(weeks["2027-W01"]["week_start"], "2027-01-04")
        self.assertEqual(
            {c["cause"]: c["count"] for c in weeks["2027-W01"]["causes"]},
            {"uncategorised": 1},
        )

        status, page = day.get(f"/batch/{batch_id}/error-trend")
        self.assertEqual(status, 200)
        for text in (
            "2026-W52",
            "2026-W53",
            "2027-W01",
            "sarcasm missed",
            "neutral overuse",
            "uncategorised",
        ):
            self.assertIn(text, page)

        status, raw, _ = day.request("GET", f"/batch/{batch_id}/error-trend.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
        # Pareto by hand: sarcasm 2 of 4 = 50.00, cumulative 50.00;
        # neutral overuse 1 = 25.00, cumulative 75.00; uncategorised
        # 1 = 25.00, cumulative 100.00 (ties rank by name).
        for text in ("Causes ranked (Pareto)", "50.00%", "75.00%", "100.00%"):
            self.assertIn(text, page)
        self.assertEqual(
            rows[0],
            [
                "week",
                "week_start",
                "cause",
                "count",
                "week_total",
                "cause_total",
                "cause_share_percent",
                "cause_cumulative_percent",
                "cause_week_share_percent",
                "cause_concentration_hhi",
                "median_weekly_errors",
            ],
        )
        self.assertIn(
            [
                "2026-W52",
                "2026-12-21",
                "sarcasm missed",
                "1",
                "2",
                "2",
                "50.00",
                "50.00",
                "50.00",
                "0.3750",
                "1.00",
            ],
            rows,
        )
        self.assertIn(
            [
                "2026-W52",
                "2026-12-21",
                "neutral overuse",
                "1",
                "2",
                "1",
                "25.00",
                "75.00",
                "50.00",
                "0.3750",
                "1.00",
            ],
            rows,
        )
        self.assertIn(
            [
                "2026-W53",
                "2026-12-28",
                "sarcasm missed",
                "1",
                "1",
                "2",
                "50.00",
                "50.00",
                "100.00",
                "0.3750",
                "1.00",
            ],
            rows,
        )
        self.assertIn(
            [
                "2027-W01",
                "2027-01-04",
                "uncategorised",
                "1",
                "1",
                "1",
                "25.00",
                "100.00",
                "100.00",
                "0.3750",
                "1.00",
            ],
            rows,
        )
        self.assertEqual(len(rows), 5)

    def test_detection_batch_refused_by_name(self) -> None:
        result = parse_csv("id,text\nT1,message\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "boxes", "detection", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        with self.assertRaises(StoreError) as ctx:
            self.store.error_cause_trend(batch_id)
        self.assertIn("detection", str(ctx.exception))
        status, raw, _ = self.day.request("GET", f"/batch/{batch_id}/error-trend.csv")
        self.assertEqual(status, 400)
        self.assertIn("detection", raw.decode())


if __name__ == "__main__":
    unittest.main()
