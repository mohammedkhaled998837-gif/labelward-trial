"""Median month assignments per labeler in the month labelers sheet.

Hand-calculated first: in the period Sara5359 carries 3
assignments, Omar5359 carries 1 and Mona5359 carries 2; sorted
counts 1/2/3, so the median is 2.00 beside Labelers 3, on the
printed sheet and every CSV row. Adding Karl5359 with 4
assignments makes sorted counts 1/2/3/4, even median (2+3)/2 =
2.50 beside Labelers 4. An empty period is undefined and CSV
header only. Unit counts 7/1/7/12: sorted 1/7/7/12, median 7;
a labeler row recorded with no assignments counts its recorded
zero.
"""

import csv
import io
import unittest
from fractions import Fraction
from typing import cast

from labelward.import_csv import parse_csv
from labelward.pages.month_labelers_print import (
    median_month_assignments_per_labeler,
)
from labelward.store_periods_month_types import MonthPersonRow
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]
PERIOD = "start=2000-01-01&end=2100-01-01"


def _rows(counts: list[int]) -> list[MonthPersonRow]:
    return [cast(MonthPersonRow, {"assignments": count}) for count in counts]


class MonthAssignmentsMedianLabelerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def _batch(self, name: str, tasks: int, labeler_name: str) -> None:
        labeler, _ = self.store.add_labeler(labeler_name)
        lines = ["id,text"] + [
            f"{name}-{index},task {index} 5359" for index in range(tasks)
        ]
        result = parse_csv("\n".join(lines) + "\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.store.assign_batch(batch_id, [labeler["id"]], 0)

    def test_median_month_assignments_per_labeler(self) -> None:
        self.assertEqual(
            median_month_assignments_per_labeler(_rows([7, 1, 7, 12])),
            Fraction(7),
        )
        self.assertEqual(
            median_month_assignments_per_labeler(_rows([3, 4])),
            Fraction(7, 2),
        )
        self.assertEqual(
            median_month_assignments_per_labeler(_rows([0, 2])),
            Fraction(1),
        )
        self.assertIsNone(median_month_assignments_per_labeler([]))

        day = self.day
        empty = "start=1990-01-01&end=1990-12-31"
        status, sheet = day.get(f"/month/labelers/print?{empty}")
        self.assertEqual(status, 200)
        self.assertIn("Labelers 0", sheet)
        self.assertIn("Median month assignments per labeler: undefined", sheet)
        status, raw = day.get(f"/month/labelers.csv?{empty}")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1)
        self.assertEqual(len(rows[0]), 17)
        self.assertEqual(rows[0][-1], "median_month_assignments_per_labeler")

        self._batch("Alpha5359", 3, "Sara5359")
        self._batch("Beta5359", 1, "Omar5359")
        self._batch("Gamma5359", 2, "Mona5359")
        status, sheet = day.get(f"/month/labelers/print?{PERIOD}")
        self.assertEqual(status, 200)
        self.assertIn("Labelers 3", sheet)
        self.assertIn("Median month assignments per labeler: 2.00", sheet)
        status, raw = day.get(f"/month/labelers.csv?{PERIOD}")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[0][-1], "median_month_assignments_per_labeler")
        self.assertTrue(all(row[-1] == "2.00" for row in rows[1:]))

        self._batch("Delta5359", 4, "Karl5359")
        status, sheet = day.get(f"/month/labelers/print?{PERIOD}")
        self.assertEqual(status, 200)
        self.assertIn("Labelers 4", sheet)
        self.assertIn("Median month assignments per labeler: 2.50", sheet)
        status, raw = day.get(f"/month/labelers.csv?{PERIOD}")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 5)
        self.assertTrue(all(row[-1] == "2.50" for row in rows[1:]))


if __name__ == "__main__":
    unittest.main()
