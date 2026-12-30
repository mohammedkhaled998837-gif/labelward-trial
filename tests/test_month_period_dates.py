"""Month period dates are read strictly as YYYY-MM-DD.

The basic (20440719) and week-date (2044-W29-4) ISO forms that
date.fromisoformat also reads must be refused by name at the report
step, not silently compared as strings against recorded dates so a
batch inside the written period falls outside the report.
"""

import unittest

from labelward.importers import parse_csv
from labelward.store import Store, StoreError

LABELS = ["positive", "negative"]


class MonthPeriodDatesTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        result = parse_csv("id,text\n1,a\n2,b\n3,c\n", LABELS)
        assert not result["errors"], result["errors"]
        self.store.create_batch_from_import(
            "July batch",
            "classification",
            LABELS,
            "csv",
            result,
            recorded_date="2044-07-19",
        )

    def test_basic_iso_period_refused_by_name(self) -> None:
        with self.assertRaises(StoreError) as caught:
            self.store.month("20440701", "20440731")
        self.assertIn("20440701", str(caught.exception))
        self.assertIn("YYYY-MM-DD", str(caught.exception))

    def test_week_date_period_refused_by_name(self) -> None:
        with self.assertRaises(StoreError) as caught:
            self.store.month("2044-W27-1", "2044-W31-7")
        self.assertIn("2044-W27-1", str(caught.exception))
        self.assertIn("YYYY-MM-DD", str(caught.exception))

    def test_real_period_counts_the_batch(self) -> None:
        report = self.store.month("2044-07-01", "2044-07-31")
        self.assertEqual(report["totals"]["imported"], 3)
        self.assertEqual([b["name"] for b in report["batches"]], ["July batch"])

    def test_single_day_period_counts_the_batch(self) -> None:
        report = self.store.month("2044-07-19", "2044-07-19")
        self.assertEqual(report["totals"]["imported"], 3)

    def test_reversed_and_impossible_periods_still_refused(self) -> None:
        with self.assertRaises(StoreError):
            self.store.month("2044-07-31", "2044-07-01")
        with self.assertRaises(StoreError) as caught:
            self.store.month("2044-02-30", "2044-03-01")
        self.assertIn("YYYY-MM-DD", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
