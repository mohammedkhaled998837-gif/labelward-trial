"""Sheet 5745: wage corrections moved out of wages_statement.py.

Code move only, no behaviour change: both modules stay under the
500-line delivery limit, the corrections pages still hang off the
statement mixin, and the old import path for the median helper
still resolves to the same function.
"""

import unittest
from fractions import Fraction
from pathlib import Path

from labelward.pages import wages_corrections, wages_statement
from labelward.pages.wages_statement import (
    WagesStatementPagesMixin,
    median_wage_corrections_per_entry,
)

PAGES = Path(__file__).resolve().parents[1] / "labelward" / "pages"


class WagesSplit5745Test(unittest.TestCase):
    def test_both_modules_under_500_lines(self) -> None:
        for name in ("wages_statement.py", "wages_corrections.py"):
            lines = (PAGES / name).read_text(encoding="utf-8").splitlines()
            self.assertLess(len(lines), 500, name)

    def test_corrections_pages_still_on_statement_mixin(self) -> None:
        self.assertTrue(
            issubclass(
                WagesStatementPagesMixin,
                wages_corrections.WagesCorrectionsPagesMixin,
            )
        )
        for method in ("wage_corrections_print_page", "wage_corrections_csv"):
            self.assertTrue(callable(getattr(WagesStatementPagesMixin, method)))

    def test_median_helper_same_function_via_old_path(self) -> None:
        self.assertIs(
            median_wage_corrections_per_entry,
            wages_corrections.median_wage_corrections_per_entry,
        )
        self.assertIs(
            wages_statement.median_wage_corrections_per_entry,
            wages_corrections.median_wage_corrections_per_entry,
        )
        # Hand check: counts 1 and 2 -> mean of the two middles = 3/2.
        self.assertEqual(median_wage_corrections_per_entry([2, 1]), Fraction(3, 2))
        self.assertIsNone(median_wage_corrections_per_entry([]))


if __name__ == "__main__":
    unittest.main()
