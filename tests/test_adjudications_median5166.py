"""Median adjudications per actor beside the batch register.

Hand-calculated first: Alpha5166 adjudicates 3 times,
Beta5166 once and Gamma5166 twice in the same batch.
Counts sorted 1/2/3, so the median is 2.00 beside
Adjudications 6, on the printed register and every CSV row.
Adding Delta5166 with 4 adjudications makes counts 1/2/3/4
and the even median (2+3)/2 = 2.50 beside Adjudications 10.
A batch with no adjudication is undefined, never 0, CSV
header only.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.importers import parse_csv
from labelward.pages.adjudications_print import median_adjudications_per_actor
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def make_batch(day: HttpDay, name: str) -> int:
    result = parse_csv("id,text\nt-1,one\nt-2,two\nt-3,three\nt-4,four\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = day.store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    return int(batch_id)


class AdjudicationsMedianTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.main = make_batch(self.day, "Adjudications median main")
        self.empty = make_batch(self.day, "Adjudications median empty")
        self.item_id = self.store.list_items(self.main)[0]["id"]

    def tearDown(self) -> None:
        self.day.close()

    def _adjudicate(self, actor: str, count: int) -> None:
        for number in range(count):
            self.store.adjudicate(
                self.item_id,
                [{"label": "positive", "bbox": None, "coord": None}],
                f"reason {actor} {number}",
                actor,
            )

    def _csv_rows(self, batch_id: int) -> list[list[str]]:
        status, raw = self.day.get(f"/batch/{batch_id}/adjudications.csv")
        self.assertEqual(status, 200)
        return list(csv.reader(io.StringIO(raw)))

    def test_empty_undefined(self) -> None:
        status, sheet = self.day.get(f"/batch/{self.empty}/adjudications/print")
        self.assertEqual(status, 200)
        self.assertIn("Adjudications 0", sheet)
        self.assertIn("Median adjudications per actor: undefined", sheet)
        self.assertEqual(
            self._csv_rows(self.empty),
            [["detail", "adjudicated_by", "when", "median_adjudications_per_actor"]],
        )

    def test_median_odd_then_even(self) -> None:
        self._adjudicate("Alpha5166", 3)
        self._adjudicate("Beta5166", 1)
        self._adjudicate("Gamma5166", 2)

        status, sheet = self.day.get(f"/batch/{self.main}/adjudications/print")
        self.assertEqual(status, 200)
        self.assertIn("Adjudications 6", sheet)
        self.assertIn("Median adjudications per actor: 2.00", sheet)
        rows = self._csv_rows(self.main)
        self.assertEqual(rows[0][-1], "median_adjudications_per_actor")
        self.assertEqual([r[-1] for r in rows[1:]], ["2.00"] * 6)

        self._adjudicate("Delta5166", 4)

        status, sheet = self.day.get(f"/batch/{self.main}/adjudications/print")
        self.assertEqual(status, 200)
        self.assertIn("Adjudications 10", sheet)
        self.assertIn("Median adjudications per actor: 2.50", sheet)
        rows = self._csv_rows(self.main)
        self.assertEqual([r[-1] for r in rows[1:]], ["2.50"] * 10)

    def test_unit_unrecorded_actor_outside(self) -> None:
        def entry(actor: str | None) -> dict[str, object]:
            return {"actor": actor}

        self.assertIsNone(median_adjudications_per_actor([]))
        self.assertIsNone(median_adjudications_per_actor([entry(None), entry("  ")]))
        self.assertEqual(
            median_adjudications_per_actor(
                [entry("Alpha5166"), entry("Alpha5166"), entry(None)]
            ),
            Fraction(2),
        )


if __name__ == "__main__":
    unittest.main()
