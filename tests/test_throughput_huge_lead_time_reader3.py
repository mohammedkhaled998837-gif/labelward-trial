"""Huge recorded lead times stay numbers, never infinity.

Worked example: two answers at 1e308 seconds each. Total is
2e308, mean and median are 1e308, median absolute deviation is 0,
and tasks per hour is 2 * 3600 / 2e308 = 3.6e-305, printed
0.0000 at four places. No figure is infinite.
"""

import unittest
from decimal import Decimal

from labelward.throughput import throughput_csv, throughput_report


class HugeLeadTimeTest(unittest.TestCase):
    def test_two_huge_times_do_not_overflow_to_infinity(self) -> None:
        report = throughput_report(
            [(1, "Mona")],
            [(1, "Mona", 1e308), (1, "Mona", 1e308)],
        )
        row = report["labelers"][0]
        self.assertEqual(row["total_seconds"], Decimal("2E+308"))
        self.assertEqual(row["mean_seconds"], Decimal("1E+308"))
        self.assertEqual(row["median_seconds"], Decimal("1E+308"))
        self.assertEqual(row["median_absolute_deviation_seconds"], Decimal(0))
        self.assertNotIn("inf", throughput_csv(report))


if __name__ == "__main__":
    unittest.main()
