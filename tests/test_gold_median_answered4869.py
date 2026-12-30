"""Median answered count per active gold task.

Worked example first: active answered counts 0, 1, 3, and 6 sort
to 0/1/3/6, so the median is (1 + 3) / 2 = 2.00 beside 10 answers
in total. A withdrawn task with 100 answers stays out. Odd counts
0/2/9 give median 2.00. With no active gold task the median is
undefined, never 0.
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


class GoldMedianAnsweredTest(unittest.TestCase):
    def test_median_counts_every_active_task_once(self) -> None:
        report = difficulty_report(
            [
                gold_row(1, 0, 0, "active"),
                gold_row(2, 1, 1, "active"),
                gold_row(3, 3, 2, "active"),
                gold_row(4, 6, 3, "active"),
                gold_row(5, 100, 100, "withdrawn"),
            ],
            {},
        )
        self.assertEqual(report["answered"], 10)
        self.assertEqual(report["median_answered_per_active_task"], 2.0)
        rows = list(csv.DictReader(io.StringIO(difficulty_csv("b", report).decode())))
        self.assertEqual(
            {row["median_answered_per_active_gold_task"] for row in rows},
            {"2.00"},
        )

    def test_odd_and_empty_are_honest(self) -> None:
        odd = difficulty_report(
            [
                gold_row(1, 0, 0, "active"),
                gold_row(2, 2, 1, "active"),
                gold_row(3, 9, 9, "active"),
            ],
            {},
        )
        self.assertEqual(odd["median_answered_per_active_task"], 2.0)
        empty = difficulty_report([gold_row(1, 4, 4, "withdrawn")], {})
        self.assertIsNone(empty["median_answered_per_active_task"])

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
                    "batch_name": "gold-median-answered-batch",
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
            labelers = {entry["name"]: entry["id"] for entry in store.list_labelers()}
            self.assertEqual(
                store.import_gold_csv(batch_id, GOLD_CSV, "QA lead")["added"], 6
            )
            self.assertEqual(
                store.assign_gold(
                    batch_id, [labelers[name] for name in ANSWERS], "QA lead"
                ),
                12,
            )
            for name, by_external_id in ANSWERS.items():
                queue = {
                    assignment["external_id"]: assignment
                    for assignment in store.assignments_for_labeler(labelers[name])
                }
                for external_id, label in by_external_id.items():
                    status, _, loc = day.post_form(
                        f"/assignment/{queue[external_id]['id']}/submit",
                        {"label": label},
                    )
                    self.assertEqual(status, 303, loc)
                    self.assertNotIn("err=", loc or "")
            withdrawn_item = next(
                gold["item_id"]
                for gold in store.list_gold(batch_id)
                if gold["external_id"] == "W"
            )
            store.set_gold_status(
                batch_id, withdrawn_item, "withdrawn", "QA lead", "answer disputed"
            )
            for path in (
                f"/batch/{batch_id}/gold-difficulty",
                f"/batch/{batch_id}/gold-difficulty/print",
            ):
                status, body = day.get(path)
                self.assertEqual(status, 200)
                self.assertIn("Median answered per active gold task", body)
                self.assertIn("2.00", body)
            status, raw, _ = day.request(
                "GET", f"/batch/{batch_id}/gold-difficulty.csv"
            )
            self.assertEqual(status, 200)
            rows = list(csv.DictReader(io.StringIO(raw.decode())))
            self.assertEqual(
                {row["median_answered_per_active_gold_task"] for row in rows},
                {"2.00"},
            )
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
