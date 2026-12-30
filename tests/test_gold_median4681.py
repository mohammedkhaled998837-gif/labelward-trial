"""Median gold-task correct rate beside the overall rate.

Worked example first, two labelers per task: rates 0/2 = 0.0%,
1/2 = 50.0%, 2/2 = 100.0% and 2/2 = 100.0%. Sorted 0, 50, 100,
100, so the median task rate is (50 + 100) / 2 = 75.0%, weighting
every answered task equally. The overall rate weights every answer
equally: 5 correct of 8 answered = 62.5%. An unanswered task and a
withdrawn task stay out of both. No answered active task means the
median is undefined, never 0.
"""

import csv
import io
import json
import unittest

from labelward.gold_difficulty import difficulty_csv, difficulty_report
from labelward.store_gold_reports import GoldRow
from tests.http_helper import HttpDay

GOLD_CSV = (
    b"external_id,text,expected_label\n"
    b"H,hard gold,neutral\n"
    b"M,mid gold,negative\n"
    b"E,easy gold,positive\n"
    b"F,full gold,positive\n"
    b"U,unanswered gold,positive\n"
    b"W,withdrawn gold,negative\n"
)
ANSWERS = {
    "Sara": {"H": "positive", "M": "negative", "E": "positive", "F": "positive"},
    "Omar": {"H": "positive", "M": "positive", "E": "positive", "F": "positive"},
}


def gold_row(item_id: int, answered: int, correct: int, status: str) -> GoldRow:
    return {
        "item_id": item_id,
        "external_id": f"g-{item_id}",
        "text": "gold",
        "expected_label": "positive",
        "status": status,
        "assigned": answered,
        "answered": answered,
        "correct": correct,
    }


class GoldMedianTest(unittest.TestCase):
    def test_median_weights_tasks_equally(self) -> None:
        report = difficulty_report(
            [
                gold_row(1, 2, 0, "active"),
                gold_row(2, 2, 1, "active"),
                gold_row(3, 2, 2, "active"),
                gold_row(4, 2, 2, "active"),
                gold_row(5, 0, 0, "active"),
                gold_row(6, 10, 0, "withdrawn"),
            ],
            {},
        )
        self.assertEqual(report["median_task_rate"], 0.75)
        self.assertEqual(report["overall_rate"], 0.625)
        rows = list(csv.DictReader(io.StringIO(difficulty_csv("b", report).decode())))
        self.assertEqual(
            {row["median_task_correct_rate_percent"] for row in rows}, {"75.0"}
        )

    def test_no_answered_task_is_undefined(self) -> None:
        report = difficulty_report(
            [gold_row(1, 0, 0, "active"), gold_row(2, 4, 4, "withdrawn")], {}
        )
        self.assertIsNone(report["median_task_rate"])
        self.assertIsNone(report["overall_rate"])

    def test_screen_print_and_csv_show_median(self) -> None:
        day = HttpDay()
        try:
            store = day.store
            for name in ANSWERS:
                status, _, loc = day.post_form("/labelers", {"name": name}, "/labelers")
                self.assertEqual(status, 303)
                self.assertNotIn("err=", loc or "")
            task = {
                "id": "R1",
                "data": {"text": "real one", "received_date": "2026-12-20"},
                "annotations": [],
                "predictions": [],
            }
            status, _, loc = day.post_multipart(
                "/import",
                {
                    "batch_name": "gold-median-batch",
                    "format": "label_studio",
                    "task_type": "classification",
                    "label_set": "positive\nnegative\nneutral",
                    "encoding": "utf-8",
                    "text_field": "text",
                    "image_field": "image",
                    "label_from_name": "sentiment",
                    "date_field": "received_date",
                    "annotator_map": "11=Sara\n12=Omar",
                    "date_order": "unambiguous",
                },
                "batch_file",
                "real.json",
                json.dumps([task]).encode(),
            )
            self.assertEqual(status, 303)
            self.assertNotIn("err=", loc or "")
            batch_id = store.list_batches()[0]["id"]
            labelers = {e["name"]: e["id"] for e in store.list_labelers()}
            self.assertEqual(
                store.import_gold_csv(batch_id, GOLD_CSV, "QA lead")["added"], 6
            )
            self.assertEqual(
                store.assign_gold(
                    batch_id, [labelers[name] for name in ANSWERS], "QA lead"
                ),
                12,
            )
            for name, by_ext in ANSWERS.items():
                queue = {
                    a["external_id"]: a
                    for a in store.assignments_for_labeler(labelers[name])
                }
                for ext, label in by_ext.items():
                    status, _, loc = day.post_form(
                        f"/assignment/{queue[ext]['id']}/submit", {"label": label}
                    )
                    self.assertEqual(status, 303, loc)
                    self.assertNotIn("err=", loc or "")
            w_item = next(
                g["item_id"]
                for g in store.list_gold(batch_id)
                if g["external_id"] == "W"
            )
            store.set_gold_status(
                batch_id, w_item, "withdrawn", "QA lead", "answer disputed"
            )
            for path in (
                f"/batch/{batch_id}/gold-difficulty",
                f"/batch/{batch_id}/gold-difficulty/print",
            ):
                status, body = day.get(path)
                self.assertEqual(status, 200)
                self.assertIn("Median gold-task correct rate", body)
                self.assertIn("75.0%", body)
                self.assertIn("62.5%", body)
            status, raw, _ = day.request(
                "GET", f"/batch/{batch_id}/gold-difficulty.csv"
            )
            self.assertEqual(status, 200)
            rows = list(csv.DictReader(io.StringIO(raw.decode())))
            self.assertEqual(
                {row["median_task_correct_rate_percent"] for row in rows}, {"75.0"}
            )
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
