"""Median month corrections per actor beside the register.

Hand-calculated first: in the chosen period Alpha5139 records 3
corrections, Beta5139 records 1 and Gamma5139 records 2. Counts
sorted 1/2/3, so the median is 2.00 beside Corrections 6, on the
printed register and every CSV row. Adding Delta5139 with 4
corrections makes counts 1/2/3/4 and the even median
(2+3)/2 = 2.50 beside Corrections 10. An empty period is
undefined, never 0, CSV header only.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward import exporters
from labelward.pages.month_corrections_print import (
    median_month_corrections_per_actor,
)
from tests.http_helper import HttpDay
from tests.test_final_correction import ann, build_main, items

PERIOD = "start=2000-01-01&end=2100-01-01"


class MonthCorrectionsMedianTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.main, self.companion, self.by_id, _v1 = build_main(self.store)

    def tearDown(self) -> None:
        self.day.close()

    def _correct(self, item_id: int, label: str, actor: str) -> None:
        exporters.correct_final(
            self.store,
            item_id,
            ann(label),
            f"New fact from {actor}.",
            f"Reason from {actor}.",
            actor,
        )

    def _csv_rows(self) -> list[list[str]]:
        status, raw = self.day.get(f"/month/corrections.csv?{PERIOD}")
        self.assertEqual(status, 200)
        return list(csv.reader(io.StringIO(raw)))

    def test_empty_undefined(self) -> None:
        status, sheet = self.day.get(f"/month/corrections/print?{PERIOD}")
        self.assertEqual(status, 200)
        self.assertIn("Median month corrections per actor: undefined", sheet)
        rows = self._csv_rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][-1], "median_month_corrections_per_actor")

    def test_median_odd_then_even(self) -> None:
        by_id = self.by_id
        self._correct(by_id["1"]["id"], "negative", "Alpha5139")
        self._correct(by_id["2"]["id"], "positive", "Alpha5139")
        self._correct(by_id["3"]["id"], "positive", "Alpha5139")
        self._correct(by_id["4"]["id"], "positive", "Beta5139")
        self._correct(by_id["5"]["id"], "positive", "Gamma5139")
        self._correct(by_id["6"]["id"], "negative", "Gamma5139")

        status, sheet = self.day.get(f"/month/corrections/print?{PERIOD}")
        self.assertEqual(status, 200)
        self.assertIn("Corrections 6", sheet)
        self.assertIn("Median month corrections per actor: 2.00", sheet)
        rows = self._csv_rows()
        self.assertEqual(rows[0][-1], "median_month_corrections_per_actor")
        self.assertEqual([r[-1] for r in rows[1:]], ["2.00"] * 6)

        companion = items(self.store, self.companion)
        self._correct(companion["1"]["id"], "negative", "Delta5139")
        self._correct(companion["2"]["id"], "positive", "Delta5139")
        self._correct(by_id["1"]["id"], "positive", "Delta5139")
        self._correct(by_id["2"]["id"], "negative", "Delta5139")

        status, sheet = self.day.get(f"/month/corrections/print?{PERIOD}")
        self.assertEqual(status, 200)
        self.assertIn("Corrections 10", sheet)
        self.assertIn("Median month corrections per actor: 2.50", sheet)
        rows = self._csv_rows()
        self.assertEqual([r[-1] for r in rows[1:]], ["2.50"] * 10)

    def test_unit_unrecorded_actor_outside(self) -> None:
        def entry(actor: str) -> dict[str, object]:
            return {"corrected_by": actor}

        self.assertIsNone(median_month_corrections_per_actor([]))
        self.assertIsNone(median_month_corrections_per_actor([entry(""), entry("  ")]))
        self.assertEqual(
            median_month_corrections_per_actor(
                [entry("Alpha5139"), entry("Alpha5139"), entry("")]
            ),
            Fraction(2),
        )


if __name__ == "__main__":
    unittest.main()
