"""Batch compare final share, hand-calculated.

Left: 3 final of 4 tasks = 75.00%. Right: 1 final of 8 tasks =
12.50%. Difference right minus left = -62.50 points. A side with
0 tasks has undefined final share, never 0, and a difference
against it is undefined too.
"""

import csv
import io
import unittest
from decimal import Decimal

from labelward.batch_compare import CompareSide, compare_csv, compare_report


def side(name: str, tasks: int, final: int) -> CompareSide:
    return {
        "batch_id": 1,
        "name": name,
        "tasks": tasks,
        "agreed": 0,
        "compared": 0,
        "agreement_percent": None,
        "kappa": None,
        "alpha": None,
        "final": final,
        "final_percent": (
            None
            if tasks == 0
            else (Decimal(final) * 100 / Decimal(tasks)).quantize(Decimal("0.01"))
        ),
        "no_final": tasks - final,
        "adjudications": 0,
        "adjudication_percent": None if tasks == 0 else Decimal("0.00"),
        "open_rework": 0,
        "open_rework_percent": None if tasks == 0 else Decimal("0.00"),
        "pairs": 0,
        "median_compare_compared_per_pair": None,
    }


class CompareFinalPercentTest(unittest.TestCase):
    def test_final_share_and_difference(self) -> None:
        report = compare_report(side("left", 4, 3), side("right", 8, 1))
        self.assertEqual(str(report["left"]["final_percent"]), "75.00")
        self.assertEqual(str(report["right"]["final_percent"]), "12.50")
        self.assertEqual(str(report["difference"]["final_percent"]), "-62.50")
        rows = list(csv.DictReader(io.StringIO(compare_csv(report))))
        self.assertEqual(
            [row["final_percent"] for row in rows], ["75.00", "12.50", "-62.50"]
        )

    def test_zero_tasks_undefined(self) -> None:
        report = compare_report(side("empty", 0, 0), side("right", 8, 1))
        self.assertIsNone(report["left"]["final_percent"])
        self.assertIsNone(report["difference"]["final_percent"])
        rows = list(csv.DictReader(io.StringIO(compare_csv(report))))
        self.assertEqual(rows[0]["final_percent"], "undefined")
        self.assertEqual(rows[2]["final_percent"], "undefined")


if __name__ == "__main__":
    unittest.main()
