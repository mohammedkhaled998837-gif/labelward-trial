"""Median final corrections per actor beside the batch register.

Hand-calculated first: Alpha5225 corrects 3 delivered finals,
Beta5225 one and Gamma5225 two in the same batch. Counts
sorted 1/2/3, so the median is 2.00 beside Corrections 6, on
the printed register and every CSV row. Adding Delta5225 with
4 corrections makes counts 1/2/3/4 and the even median
(2+3)/2 = 2.50 beside Corrections 10. A batch with no
correction is undefined, never 0, CSV header only.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward import exporters
from labelward.pages.final_corrections_print import (
    median_final_corrections_per_actor,
)
from tests.http_helper import HttpDay
from tests.test_final_correction import ann, build_main


class FinalCorrectionsMedianTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.main, self.companion, self.by_id, _v1 = build_main(self.store)

    def tearDown(self) -> None:
        self.day.close()

    def _correct(self, actor: str, pairs: list[tuple[str, str]]) -> None:
        for external_id, label in pairs:
            exporters.correct_final(
                self.store,
                self.by_id[external_id]["id"],
                ann(label),
                "New fact landed.",
                "Correction stands.",
                actor,
            )

    def _csv_rows(self, batch_id: int) -> list[list[str]]:
        status, raw = self.day.get(f"/batch/{batch_id}/final-corrections.csv")
        self.assertEqual(status, 200)
        return list(csv.reader(io.StringIO(raw)))

    def test_median_beside_register_and_every_csv_row(self) -> None:
        self._correct(
            "Alpha5225", [("1", "negative"), ("2", "positive"), ("3", "positive")]
        )
        self._correct("Beta5225", [("4", "positive")])
        self._correct("Gamma5225", [("5", "positive"), ("6", "negative")])

        status, sheet = self.day.get(f"/batch/{self.main}/final-corrections/print")
        self.assertEqual(status, 200)
        self.assertIn("Corrections 6", sheet)
        self.assertIn("Median final corrections per actor: 2.00", sheet)
        rows = self._csv_rows(self.main)
        header, data = rows[0], rows[1:]
        self.assertEqual(header[-1], "median_final_corrections_per_actor")
        self.assertEqual(len(data), 6)
        for row in data:
            self.assertEqual(row[-1], "2.00")

        self._correct(
            "Delta5225",
            [
                ("1", "positive"),
                ("2", "negative"),
                ("3", "negative"),
                ("4", "negative"),
            ],
        )
        status, sheet = self.day.get(f"/batch/{self.main}/final-corrections/print")
        self.assertEqual(status, 200)
        self.assertIn("Corrections 10", sheet)
        self.assertIn("Median final corrections per actor: 2.50", sheet)
        rows = self._csv_rows(self.main)
        self.assertEqual(len(rows), 11)
        for row in rows[1:]:
            self.assertEqual(row[-1], "2.50")

    def test_empty_batch_undefined_header_only(self) -> None:
        status, sheet = self.day.get(f"/batch/{self.companion}/final-corrections/print")
        self.assertEqual(status, 200)
        self.assertIn("Median final corrections per actor: undefined", sheet)
        rows = self._csv_rows(self.companion)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][-1], "median_final_corrections_per_actor")

    def test_helper_unrecorded_actor_outside(self) -> None:
        self.assertIsNone(median_final_corrections_per_actor([]))
        self.assertIsNone(
            median_final_corrections_per_actor(
                [{"corrected_by": ""}, {"corrected_by": "  "}, {}]
            )
        )
        self.assertEqual(
            median_final_corrections_per_actor(
                [{"corrected_by": "A"}] * 3
                + [{"corrected_by": "B"}]
                + [{"corrected_by": "C"}] * 2
                + [{"corrected_by": ""}]
            ),
            Fraction(2),
        )


if __name__ == "__main__":
    unittest.main()
