"""Median label set changes per actor beside the register.

Hand first: Alpha5130 adds 3 labels, Beta5130 adds 1,
Gamma5130 adds 2, and one removal has no recorded actor and
stays outside; sorted 1/2/3 median 2.00 beside Changes 7.
Delta5130 adds 4 more labels: sorted 1/2/3/4 median 2.50
beside Changes 11. A batch with no change is undefined, its
CSV current rows carrying undefined in the new last column.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from labelward.pages.label_set_print import median_label_set_changes_per_actor
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class LabelSetMedian5130Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\n1,one\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "Label set median5130", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id

    def tearDown(self) -> None:
        self.day.close()

    def add(self, actor: str, count: int) -> None:
        for step in range(count):
            self.store.add_label(self.batch_id, f"{actor}-{step}", actor)

    def test_median_beside_counts_and_csv(self) -> None:
        self.assertIsNone(median_label_set_changes_per_actor([]))
        status, sheet = self.day.get(f"/batch/{self.batch_id}/label-set/print")
        self.assertEqual(status, 200)
        self.assertIn("Median label set changes per actor: undefined", sheet)
        status, raw = self.day.get(f"/batch/{self.batch_id}/label-set.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            [
                "row",
                "label_or_detail",
                "by",
                "when",
                "median_label_set_changes_per_actor",
            ],
        )
        self.assertEqual([row[4] for row in rows[1:]], ["undefined"] * 2)

        self.add("Alpha5130", 3)
        self.add("Beta5130", 1)
        self.add("Gamma5130", 2)
        self.assertTrue(self.store.remove_label(self.batch_id, "Beta5130-0"))
        status, sheet = self.day.get(f"/batch/{self.batch_id}/label-set/print")
        self.assertIn("Changes 7", sheet)
        self.assertIn("Median label set changes per actor: 2.00", sheet)
        status, raw = self.day.get(f"/batch/{self.batch_id}/label-set.csv")
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual([row[4] for row in rows[1:]], ["2.00"] * (len(rows) - 1))

        self.add("Delta5130", 4)
        status, sheet = self.day.get(f"/batch/{self.batch_id}/label-set/print")
        self.assertIn("Changes 11", sheet)
        self.assertIn("Median label set changes per actor: 2.50", sheet)
        status, raw = self.day.get(f"/batch/{self.batch_id}/label-set.csv")
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual([row[4] for row in rows[1:]], ["2.50"] * (len(rows) - 1))


if __name__ == "__main__":
    unittest.main()
