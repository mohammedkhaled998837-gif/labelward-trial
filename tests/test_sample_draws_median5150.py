"""Median sample draws per actor beside the batch register.

Hand-calculated first: Alpha5150 draws 3 review samples,
Beta5150 draws 1 and Gamma5150 draws 2 in the same batch.
Counts sorted 1/2/3, so the median is 2.00 beside Sample
draws 6, on the printed register and every CSV row. Adding
Delta5150 with 4 draws makes counts 1/2/3/4 and the even
median (2+3)/2 = 2.50 beside Sample draws 10. A batch with
no draw is undefined, never 0, CSV header only.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.importers import parse_csv
from labelward.pages.sample_draws_print import median_sample_draws_per_actor
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def make_batch(day: HttpDay, name: str) -> int:
    result = parse_csv("id,text\nt-1,one\nt-2,two\nt-3,three\nt-4,four\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = day.store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    return int(batch_id)


class SampleDrawsMedianTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.main = make_batch(self.day, "Sample draws median main")
        self.empty = make_batch(self.day, "Sample draws median empty")
        sara, _ = self.store.add_labeler("Sara5150")
        omar, _ = self.store.add_labeler("Omar5150")
        outcome = self.store.assign_batch(self.main, [sara["id"], omar["id"]], 4)
        self.assertEqual(outcome["created"], 8)
        for labeler in (sara, omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                if assignment["batch_id"] == self.main:
                    self.store.submit(
                        assignment["id"],
                        [{"label": "positive", "bbox": None, "coord": None}],
                    )
        self.seed = 5150

    def tearDown(self) -> None:
        self.day.close()

    def _draw(self, actor: str, count: int) -> None:
        for _ in range(count):
            self.seed += 1
            self.store.draw_review_sample(self.main, "1", str(self.seed), "95", actor)

    def _csv_rows(self, batch_id: int) -> list[list[str]]:
        status, raw = self.day.get(f"/batch/{batch_id}/sample-draws.csv")
        self.assertEqual(status, 200)
        return list(csv.reader(io.StringIO(raw)))

    def test_empty_undefined(self) -> None:
        status, sheet = self.day.get(f"/batch/{self.empty}/sample-draws/print")
        self.assertEqual(status, 200)
        self.assertIn("Sample draws 0", sheet)
        self.assertIn("Median sample draws per actor: undefined", sheet)
        self.assertEqual(
            self._csv_rows(self.empty),
            [["detail", "drawn_by", "when", "median_sample_draws_per_actor"]],
        )

    def test_median_odd_then_even(self) -> None:
        self._draw("Alpha5150", 3)
        self._draw("Beta5150", 1)
        self._draw("Gamma5150", 2)

        status, sheet = self.day.get(f"/batch/{self.main}/sample-draws/print")
        self.assertEqual(status, 200)
        self.assertIn("Sample draws 6", sheet)
        self.assertIn("Median sample draws per actor: 2.00", sheet)
        rows = self._csv_rows(self.main)
        self.assertEqual(rows[0][-1], "median_sample_draws_per_actor")
        self.assertEqual([r[-1] for r in rows[1:]], ["2.00"] * 6)

        self._draw("Delta5150", 4)

        status, sheet = self.day.get(f"/batch/{self.main}/sample-draws/print")
        self.assertEqual(status, 200)
        self.assertIn("Sample draws 10", sheet)
        self.assertIn("Median sample draws per actor: 2.50", sheet)
        rows = self._csv_rows(self.main)
        self.assertEqual([r[-1] for r in rows[1:]], ["2.50"] * 10)

    def test_unit_unrecorded_actor_outside(self) -> None:
        def entry(actor: str | None) -> dict[str, object]:
            return {"actor": actor}

        self.assertIsNone(median_sample_draws_per_actor([]))
        self.assertIsNone(median_sample_draws_per_actor([entry(None), entry("  ")]))
        self.assertEqual(
            median_sample_draws_per_actor(
                [entry("Alpha5150"), entry("Alpha5150"), entry(None)]
            ),
            Fraction(2),
        )


if __name__ == "__main__":
    unittest.main()
