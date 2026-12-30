"""Median answer versions per task on the revision timeline.

Four tasks carry 2, 3, 2, and 1 answer versions. Sorted, the
counts are 1, 2, 2, 3, so the median is (2 + 2) / 2 = 2.00,
beside 8 answer versions over 4 tasks. A batch whose only task
has no answer has a real median of 0.00; no tasks at all is
undefined, never 0.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from labelward.revisions import revisions_csv, revisions_report
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral"]


def answer(label: str) -> list[dict[str, object]]:
    return [{"label": label, "bbox": None, "coord": None}]


class RevisionsMedianVersionsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        sara, _ = self.store.add_labeler("Sara4828")
        omar, _ = self.store.add_labeler("Omar4828")
        lines = ["id,text"] + [f"R{i},message {i}" for i in range(1, 5)]
        result = parse_csv("\n".join(lines) + "\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "revisions-median-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        self.store.assign_batch(batch_id, [sara["id"], omar["id"]], 3)
        by_key = {}
        for labeler in (sara, omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                by_key[(assignment["external_id"], labeler["name"])] = assignment
        submit = self.store.submit
        submit(by_key[("R1", "Sara4828")]["id"], answer("positive"))
        submit(by_key[("R1", "Omar4828")]["id"], answer("negative"))
        submit(by_key[("R2", "Sara4828")]["id"], answer("positive"))
        submit(by_key[("R2", "Omar4828")]["id"], answer("negative"))
        submit(by_key[("R2", "Sara4828")]["id"], answer("negative"))
        submit(by_key[("R3", "Sara4828")]["id"], answer("neutral"))
        submit(by_key[("R3", "Omar4828")]["id"], answer("neutral"))
        r4 = [
            assignment
            for (external_id, _), assignment in by_key.items()
            if external_id == "R4"
        ]
        self.assertEqual(len(r4), 1)
        submit(r4[0]["id"], answer("positive"))

    def tearDown(self) -> None:
        self.day.close()

    def test_median_versions_screen_print_and_csv(self) -> None:
        report = self.store.answer_revisions(self.batch_id)
        self.assertEqual(report["tasks"], 4)
        self.assertEqual(report["answer_versions"], 8)
        self.assertEqual(report["median_answer_versions"], 2.0)

        status, page = self.day.get(f"/batch/{self.batch_id}/revisions")
        self.assertEqual(status, 200)
        self.assertIn("median answer versions per task 2.00", page)
        self.assertIn("Median answer versions per task", page)

        status, printed = self.day.get(f"/batch/{self.batch_id}/revisions/print")
        self.assertEqual(status, 200)
        self.assertIn("median answer versions per task 2.00", printed)
        self.assertIn("Median answer versions per task", printed)

        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_id}/revisions.csv"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual(len(rows), 8)
        self.assertEqual({row["median_answer_versions"] for row in rows}, {"2.00"})

    def test_no_answer_is_zero_and_no_tasks_is_undefined(self) -> None:
        result = parse_csv("id,text\nR9,unanswered\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "revisions-median-empty", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        report = self.store.answer_revisions(batch_id)
        self.assertEqual(report["tasks"], 1)
        self.assertEqual(report["median_answer_versions"], 0.0)

        status, page = self.day.get(f"/batch/{batch_id}/revisions")
        self.assertEqual(status, 200)
        self.assertIn("median answer versions per task 0.00", page)

        status, printed = self.day.get(f"/batch/{batch_id}/revisions/print")
        self.assertEqual(status, 200)
        self.assertIn("median answer versions per task 0.00", printed)

        status, raw, _ = self.day.request("GET", f"/batch/{batch_id}/revisions.csv")
        self.assertEqual(status, 200)
        reader = csv.DictReader(io.StringIO(raw.decode()))
        self.assertIn("median_answer_versions", reader.fieldnames or [])
        self.assertEqual(list(reader), [])

        empty = revisions_report([], [], [])
        self.assertIsNone(empty["median_answer_versions"])
        empty_rows = list(csv.DictReader(io.StringIO(revisions_csv(empty))))
        self.assertEqual(empty_rows, [])


if __name__ == "__main__":
    unittest.main()
