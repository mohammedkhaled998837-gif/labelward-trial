"""Median active answers per task beside the task counts.

Hand-calculated first: 4 tasks; A1 answered by Sara and Omar
(2 active), A2 by both (2), A3 by Sara only after Omar's
answer is withdrawn (1 active, withdrawn stays out), A4
excluded with no answer (0). Sorted 0/1/2/2, the median is
the mean of the two middle counts, (1+2)/2 = 1.50, beside
Tasks 4 on the screen, the printable sheet and every CSV row.
Odd counts take the middle value; no task is undefined.
"""

import csv
import io
import unittest
from fractions import Fraction
from typing import cast

from labelward.import_csv import parse_csv
from labelward.items_sheet import median_answers_per_task
from labelward.store_quality_agreement import ItemStateRow
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def _state(active: int) -> ItemStateRow:
    return cast(ItemStateRow, {"active_submissions": [{} for _ in range(active)]})


class MedianAnswersPerTaskUnitTest(unittest.TestCase):
    def test_odd_even_and_empty(self) -> None:
        self.assertEqual(
            median_answers_per_task([_state(3), _state(0), _state(1)]),
            Fraction(1),
        )
        self.assertEqual(
            median_answers_per_task([_state(2), _state(2), _state(1), _state(0)]),
            Fraction(3, 2),
        )
        self.assertIsNone(median_answers_per_task([]))
        self.assertEqual(median_answers_per_task([_state(0), _state(0)]), Fraction(0))


class MedianAnswersPerTaskScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.sara, _ = self.store.add_labeler("Sara4913")
        self.omar, _ = self.store.add_labeler("Omar4913")
        lines = [
            "id,text",
            "A1,first message",
            "A2,second message",
            "A3,third message",
            "A4,fourth message",
        ]
        result = parse_csv("\n".join(lines) + "\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "tasks4913", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        self.store.assign_batch(batch_id, [self.sara["id"], self.omar["id"]], 4)
        answers = {
            (self.sara["id"], "A1"): "positive",
            (self.omar["id"], "A1"): "positive",
            (self.sara["id"], "A2"): "negative",
            (self.omar["id"], "A2"): "positive",
            (self.sara["id"], "A3"): "positive",
            (self.omar["id"], "A3"): "positive",
        }
        omar_a3 = None
        for labeler in (self.sara, self.omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                label = answers.get((labeler["id"], assignment["external_id"]))
                if label:
                    self.store.submit(assignment["id"], [{"label": label}])
                if (
                    labeler["id"] == self.omar["id"]
                    and assignment["external_id"] == "A3"
                ):
                    omar_a3 = assignment["id"]
        assert omar_a3 is not None
        self.assertTrue(self.store.withdraw_label(omar_a3, "Omar4913"))
        items = {i["external_id"]: i for i in self.store.list_items(batch_id)}
        self.store.exclude_item(items["A4"]["id"], "duplicate", "QA lead")

    def tearDown(self) -> None:
        self.day.close()

    def test_screen_print_and_csv_carry_the_median(self) -> None:
        day, batch_id = self.day, self.batch_id
        status, page = day.get(f"/batch/{batch_id}/items")
        self.assertEqual(status, 200)
        self.assertIn("Tasks 4", page)
        self.assertIn("Median answers per task: 1.50", page)
        status, sheet = day.get(f"/batch/{batch_id}/items/print")
        self.assertEqual(status, 200)
        self.assertIn("Tasks 4", sheet)
        self.assertIn("Median answers per task: 1.50", sheet)
        status, raw = day.get(f"/batch/{batch_id}/items.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertEqual(len(rows), 4)
        self.assertEqual(
            [row["median_answers_per_task"] for row in rows],
            ["1.50", "1.50", "1.50", "1.50"],
        )


if __name__ == "__main__":
    unittest.main()
