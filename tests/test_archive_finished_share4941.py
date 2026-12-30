"""Finished share beside the batch archive counts.

Hand-calculated first: 8 tasks, 3 final by agreement and 1
excluded, so finished is 4 of 8 = 50.00%. Excluding 2 more
unfinished tasks makes finished 6 of 8 = 75.00%. A batch with
no tasks has an undefined finished share, never 0, and 0
finished of 7 tasks is a true 0.00%.
"""

import csv
import io
import unittest
from decimal import Decimal

from labelward.import_csv import parse_csv
from labelward.store_batch_archive import finished_percent
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class ArchiveFinishedShareTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.sara, _ = self.store.add_labeler("Sara")
        self.omar, _ = self.store.add_labeler("Omar")
        lines = ["id,text"] + [f"t-{i},message {i}" for i in range(8)]
        result = parse_csv("\n".join(lines) + "\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "finished-share", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        self.store.assign_batch(batch_id, [self.sara["id"], self.omar["id"]], 8)
        for labeler in (self.sara, self.omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                if assignment["external_id"] in ("t-0", "t-1", "t-2"):
                    self.store.submit(assignment["id"], [{"label": "positive"}])
        items = self.store.list_items(batch_id)
        self.store.exclude_item(items[3]["id"], "duplicate", "QA lead")

    def tearDown(self) -> None:
        self.day.close()

    def test_finished_share_screen_print_csv(self) -> None:
        day, batch_id = self.day, self.batch_id
        state = self.store.batch_archive_state(batch_id)
        self.assertEqual(
            (state["tasks"], state["final"], state["excluded"]),
            (8, 3, 1),
        )
        self.assertEqual(state["finished_percent"], Decimal("50.00"))

        status, page = day.get(f"/batch/{batch_id}/archive")
        self.assertEqual(status, 200)
        self.assertIn("Finished share 50.00%", page)

        status, sheet = day.get(f"/batch/{batch_id}/archive/print")
        self.assertEqual(status, 200)
        self.assertIn("Finished share 50.00%", sheet)

        status, raw = day.get(f"/batch/{batch_id}/archive.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertEqual(rows[0]["finished_percent"], "50.00")

        items = self.store.list_items(batch_id)
        self.store.exclude_item(items[4]["id"], "blank", "QA lead")
        self.store.exclude_item(items[5]["id"], "blank", "QA lead")
        status, sheet = day.get(f"/batch/{batch_id}/archive/print")
        self.assertEqual(status, 200)
        self.assertIn("Finished share 75.00%", sheet)
        status, raw = day.get(f"/batch/{batch_id}/archive.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertEqual(rows[0]["finished_percent"], "75.00")

    def test_undefined_and_true_zero(self) -> None:
        self.assertIsNone(finished_percent(0, 0))
        self.assertEqual(finished_percent(0, 7), Decimal("0.00"))
        # Half-up at two decimals: 1/160 = 0.625 -> 0.63.
        self.assertEqual(finished_percent(1, 160), Decimal("0.63"))


if __name__ == "__main__":
    unittest.main()
