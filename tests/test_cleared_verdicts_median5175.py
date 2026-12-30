"""Median cleared verdicts per actor beside the batch register.

Hand-calculated first: Alpha5175 clears 3 recorded review
verdicts, Beta5175 clears 1 and Gamma5175 clears 2 in the same
batch. Counts sorted 1/2/3, so the median is 2.00 beside
Cleared verdicts 6, on the printed register and every CSV row.
Adding Delta5175 with 4 clears makes counts 1/2/3/4 and the
even median (2+3)/2 = 2.50 beside Cleared verdicts 10. A batch
with no clear is undefined, never 0, CSV header only.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.importers import parse_csv
from labelward.pages.cleared_verdicts_print import (
    median_cleared_verdicts_per_actor,
)
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def make_batch(day: HttpDay, name: str) -> int:
    result = parse_csv("id,text\nt-1,one\nt-2,two\nt-3,three\nt-4,four\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = day.store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    return int(batch_id)


class ClearedVerdictsMedianTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.main = make_batch(self.day, "Cleared verdicts median main")
        self.empty = make_batch(self.day, "Cleared verdicts median empty")
        sara, _ = self.store.add_labeler("Sara5175")
        omar, _ = self.store.add_labeler("Omar5175")
        outcome = self.store.assign_batch(self.main, [sara["id"], omar["id"]], 4)
        self.assertEqual(outcome["created"], 8)
        for labeler in (sara, omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                if assignment["batch_id"] == self.main:
                    self.store.submit(
                        assignment["id"],
                        [{"label": "positive", "bbox": None, "coord": None}],
                    )
        sample = self.store.draw_review_sample(self.main, "4", "5175", "95", "Lead")
        self.sample_id = sample["id"]
        detail = self.store.get_review_sample(self.sample_id)
        assert detail is not None
        self.item_id = detail["items"][0]["item_id"]

    def tearDown(self) -> None:
        self.day.close()

    def _clear(self, actor: str, count: int) -> None:
        for _ in range(count):
            self.store.record_review_verdict(
                self.main, self.sample_id, self.item_id, "correct", "Lead", ""
            )
            self.store.clear_review_verdict(
                self.main, self.sample_id, self.item_id, actor
            )

    def _csv_rows(self, batch_id: int) -> list[list[str]]:
        status, raw = self.day.get(f"/batch/{batch_id}/cleared-verdicts.csv")
        self.assertEqual(status, 200)
        return list(csv.reader(io.StringIO(raw)))

    def test_empty_undefined(self) -> None:
        status, sheet = self.day.get(f"/batch/{self.empty}/cleared-verdicts/print")
        self.assertEqual(status, 200)
        self.assertIn("Cleared verdicts 0", sheet)
        self.assertIn("Median cleared verdicts per actor: undefined", sheet)
        self.assertEqual(
            self._csv_rows(self.empty),
            [["detail", "cleared_by", "when", "median_cleared_verdicts_per_actor"]],
        )

    def test_median_odd_then_even(self) -> None:
        self._clear("Alpha5175", 3)
        self._clear("Beta5175", 1)
        self._clear("Gamma5175", 2)

        status, sheet = self.day.get(f"/batch/{self.main}/cleared-verdicts/print")
        self.assertEqual(status, 200)
        self.assertIn("Cleared verdicts 6", sheet)
        self.assertIn("Median cleared verdicts per actor: 2.00", sheet)
        rows = self._csv_rows(self.main)
        self.assertEqual(rows[0][-1], "median_cleared_verdicts_per_actor")
        self.assertEqual([r[-1] for r in rows[1:]], ["2.00"] * 6)

        self._clear("Delta5175", 4)

        status, sheet = self.day.get(f"/batch/{self.main}/cleared-verdicts/print")
        self.assertEqual(status, 200)
        self.assertIn("Cleared verdicts 10", sheet)
        self.assertIn("Median cleared verdicts per actor: 2.50", sheet)
        rows = self._csv_rows(self.main)
        self.assertEqual([r[-1] for r in rows[1:]], ["2.50"] * 10)

    def test_unit_unrecorded_actor_outside(self) -> None:
        def entry(actor: str | None) -> dict[str, object]:
            return {"actor": actor}

        self.assertIsNone(median_cleared_verdicts_per_actor([]))
        self.assertIsNone(median_cleared_verdicts_per_actor([entry(None), entry("  ")]))
        self.assertEqual(
            median_cleared_verdicts_per_actor(
                [entry("Alpha5175"), entry("Alpha5175"), entry(None)]
            ),
            Fraction(2),
        )


if __name__ == "__main__":
    unittest.main()
