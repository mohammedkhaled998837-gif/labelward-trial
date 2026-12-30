"""Median versions per issued period beside the issued register.

Hand-calculated first: four issued periods carrying 1, 3, 2 and 4
versions (withdrawn versions included, because each is still a
version in the register), sorted 1/2/3/4, so the median is
(2 + 3) / 2 = 2.50 on the Periods screen, the printable register
and every CSV row. With no issued period the median is undefined,
never 0, and the CSV is header only. No typical version count is
invented (NIST/SEMATECH e-Handbook 1.3.5.1).
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.pages.issued_reports_print import (
    median_versions_per_issued_period,
)
from tests.http_helper import HttpDay


class IssuedMedianVersionsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def _issue_versions(self, period: str, versions: int) -> None:
        for version in range(1, versions + 1):
            row = self.store.issue_period(
                "month",
                period,
                issuer="QA lead",
                issued_date=f"2027-03-{version:02d}",
                note=f"close {version}",
                reason="" if version == 1 else "previous withdrawn",
            )
            assert row is not None
            self.assertEqual(row["version_no"], version)
            if version < versions:
                self.store.withdraw_issued_period(row["id"], "corrected", "QA lead")

    def test_median_versions_screen_print_and_csv(self) -> None:
        day = self.day
        store = self.store

        # Empty register: undefined on screen and print, CSV header
        # only with the median column named.
        status, page = day.get("/periods")
        self.assertEqual(status, 200)
        self.assertIn("Median versions per issued period: undefined", page)
        status, sheet = day.get("/periods/issued/print")
        self.assertEqual(status, 200)
        self.assertIn("Median versions per issued period: undefined", sheet)
        status, raw = day.get("/periods/issued.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1)
        self.assertIn("median_versions_per_issued_period", rows[0])

        store.set_fiscal_start_month(1, actor="QA lead")
        self._issue_versions("2026-10", 1)
        self._issue_versions("2026-11", 3)
        self._issue_versions("2026-12", 2)
        self._issue_versions("2027-01", 4)

        # Counts 1, 3, 2, 4 sorted 1/2/3/4: median 2.50. Counting
        # only standing versions would give 1.00, so 2.50 also
        # proves withdrawn versions are included.
        self.assertEqual(
            median_versions_per_issued_period(store.list_issued_periods()),
            Fraction(5, 2),
        )
        status, page = day.get("/periods")
        self.assertEqual(status, 200)
        self.assertIn("Median versions per issued period: 2.50", page)
        status, sheet = day.get("/periods/issued/print")
        self.assertEqual(status, 200)
        self.assertIn("Median versions per issued period: 2.50", sheet)
        status, raw = day.get("/periods/issued.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1 + 10)
        column = rows[0].index("median_versions_per_issued_period")
        self.assertEqual([row[column] for row in rows[1:]], ["2.50"] * 10)

        # A fifth period with 10 versions: counts sorted
        # 1/2/3/4/10, so the odd median is the middle count 3.00.
        self._issue_versions("2027-02", 10)
        self.assertEqual(
            median_versions_per_issued_period(store.list_issued_periods()),
            Fraction(3),
        )
        status, page = day.get("/periods")
        self.assertEqual(status, 200)
        self.assertIn("Median versions per issued period: 3.00", page)

    def test_median_versions_helper_empty(self) -> None:
        self.assertIsNone(median_versions_per_issued_period([]))


if __name__ == "__main__":
    unittest.main()
