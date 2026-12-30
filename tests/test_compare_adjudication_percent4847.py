"""Batch compare adjudication share, hand-calculated.

Left: 1 adjudication of 4 tasks = 25.00%. Right: 3 adjudications
of 8 tasks = 37.50%. Difference right minus left = +12.50 points.
A side with 0 tasks has undefined adjudication share, never 0,
and a difference against it is undefined too. No adjudications on
a side with tasks is a true 0.00%.
"""

import csv
import io
import unittest
from decimal import Decimal

from labelward.batch_compare import (
    CompareSide,
    adjudication_percent,
    compare_csv,
    compare_report,
)


def side(name: str, tasks: int, adjudications: int) -> CompareSide:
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
        "adjudications": adjudications,
        "adjudication_percent": adjudication_percent(adjudications, tasks),
        "open_rework": 0,
        "open_rework_percent": None if tasks == 0 else Decimal("0.00"),
        "pairs": 0,
        "median_compare_compared_per_pair": None,
    }


class CompareAdjudicationPercentTest(unittest.TestCase):
    def test_share_and_difference(self) -> None:
        report = compare_report(side("left", 4, 1), side("right", 8, 3))
        self.assertEqual(report["left"]["adjudication_percent"], Decimal("25.00"))
        self.assertEqual(report["right"]["adjudication_percent"], Decimal("37.50"))
        self.assertEqual(report["difference"]["adjudication_percent"], Decimal("12.50"))
        rows = list(csv.DictReader(io.StringIO(compare_csv(report))))
        self.assertEqual(
            [row["adjudication_percent"] for row in rows],
            ["25.00", "37.50", "12.50"],
        )

    def test_zero_tasks_undefined_and_zero_adjudications_true_zero(self) -> None:
        report = compare_report(side("empty", 0, 0), side("right", 8, 0))
        self.assertIsNone(report["left"]["adjudication_percent"])
        self.assertEqual(report["right"]["adjudication_percent"], Decimal("0.00"))
        self.assertIsNone(report["difference"]["adjudication_percent"])
        rows = list(csv.DictReader(io.StringIO(compare_csv(report))))
        self.assertEqual(rows[0]["adjudication_percent"], "undefined")
        self.assertEqual(rows[1]["adjudication_percent"], "0.00")
        self.assertEqual(rows[2]["adjudication_percent"], "undefined")


if __name__ == "__main__":
    unittest.main()
