"""Batch compare open rework share, hand-calculated.

Left: 1 open rework of 8 tasks = 12.50%. Right: 3 open rework
of 4 tasks = 75.00%. Difference right minus left = +62.50 points.
A side with 0 tasks has undefined open rework share, never 0,
and a difference against it is undefined too. No open rework on
a side with tasks is a true 0.00%.
"""

import csv
import io
import unittest
from decimal import Decimal

from labelward.batch_compare import (
    CompareSide,
    compare_csv,
    compare_report,
    open_rework_percent,
)


def side(name: str, tasks: int, open_rework: int) -> CompareSide:
    return {
        "batch_id": 1,
        "name": name,
        "tasks": tasks,
        "agreed": 0,
        "compared": 0,
        "agreement_percent": None,
        "kappa": None,
        "alpha": None,
        "final": 0,
        "final_percent": None,
        "no_final": tasks,
        "adjudications": 0,
        "adjudication_percent": None,
        "open_rework": open_rework,
        "open_rework_percent": open_rework_percent(open_rework, tasks),
        "pairs": 0,
        "median_compare_compared_per_pair": None,
    }


class CompareOpenReworkPercentTest(unittest.TestCase):
    def test_share_and_difference(self) -> None:
        report = compare_report(side("left", 8, 1), side("right", 4, 3))
        self.assertEqual(report["left"]["open_rework_percent"], Decimal("12.50"))
        self.assertEqual(report["right"]["open_rework_percent"], Decimal("75.00"))
        self.assertEqual(report["difference"]["open_rework_percent"], Decimal("62.50"))
        rows = list(csv.DictReader(io.StringIO(compare_csv(report))))
        self.assertEqual(
            [row["open_rework_percent"] for row in rows],
            ["12.50", "75.00", "62.50"],
        )

    def test_zero_tasks_undefined_and_zero_rework_true_zero(self) -> None:
        report = compare_report(side("empty", 0, 0), side("right", 8, 0))
        self.assertIsNone(report["left"]["open_rework_percent"])
        self.assertEqual(report["right"]["open_rework_percent"], Decimal("0.00"))
        self.assertIsNone(report["difference"]["open_rework_percent"])
        rows = list(csv.DictReader(io.StringIO(compare_csv(report))))
        self.assertEqual(rows[0]["open_rework_percent"], "undefined")
        self.assertEqual(rows[1]["open_rework_percent"], "0.00")
        self.assertEqual(rows[2]["open_rework_percent"], "undefined")


if __name__ == "__main__":
    unittest.main()
