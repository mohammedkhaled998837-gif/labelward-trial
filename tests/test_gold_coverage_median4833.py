"""Median active gold tasks per label, hand-calculated first.

Labels positive / negative / neutral / mixed. Gold: two positive,
one negative, one neutral, none mixed; the neutral task is then
withdrawn, so active counts per label are 2, 1, 0, 0. Sorted
0, 0, 1, 2, the median (middle value, mean of the two middle
values for an even count) is (0 + 1) / 2 = 0.50 beside 2 of 4
labels covered. Restoring the neutral task makes counts 2, 1, 1, 0,
sorted 0, 1, 1, 2, median (1 + 1) / 2 = 1.00. Every label in the
batch's label set counts once, uncovered labels included at zero;
the program sets no minimum gold per label.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral", "mixed"]
GOLD_CSV = (
    b"external_id,text,expected_label\n"
    b"P1,gold p1,positive\n"
    b"P2,gold p2,positive\n"
    b"N1,gold n1,negative\n"
    b"U1,gold u1,neutral\n"
)


class GoldCoverageMedianTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\nR1,real one\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "median-batch", "classification", LABELS, "csv", result
        )
        assert batch_id is not None
        self.batch_id = batch_id
        added = self.store.import_gold_csv(self.batch_id, GOLD_CSV, "QA lead")
        self.assertEqual(added["added"], 4)
        self.u1_item = next(
            g["item_id"]
            for g in self.store.list_gold(self.batch_id)
            if g["external_id"] == "U1"
        )
        self.store.set_gold_status(
            self.batch_id, self.u1_item, "withdrawn", "QA lead", "disputed"
        )

    def tearDown(self) -> None:
        self.day.close()

    def test_median_counts_uncovered_labels_at_zero(self) -> None:
        report = self.store.gold_coverage(self.batch_id)
        self.assertEqual(report["median_active_tasks"], 0.5)
        status, page = self.day.get(f"/batch/{self.batch_id}/gold-coverage")
        self.assertEqual(status, 200)
        self.assertIn("Median active gold tasks per label", page)
        self.assertIn("0.50", page)
        status, printed = self.day.get(f"/batch/{self.batch_id}/gold-coverage/print")
        self.assertEqual(status, 200)
        self.assertIn("Median active gold tasks per label", printed)
        self.assertIn("0.50", printed)
        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_id}/gold-coverage.csv"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual(
            [row["median_active_tasks_per_label"] for row in rows],
            ["0.50"] * 4,
        )

    def test_restore_moves_median(self) -> None:
        self.store.set_gold_status(
            self.batch_id, self.u1_item, "active", "QA lead", "confirmed"
        )
        report = self.store.gold_coverage(self.batch_id)
        self.assertEqual(report["median_active_tasks"], 1.0)


if __name__ == "__main__":
    unittest.main()
