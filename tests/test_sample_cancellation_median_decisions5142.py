"""Median sample cancellation/restoration decisions per actor.

Hand-calculated first: Alpha5142 cancels sample A, restores it,
and cancels it again (3 decisions); Beta5142 cancels sample B
(1); Gamma5142 cancels sample C and restores it (2). Counts
sorted 1/2/3, so the median is 2.00 beside 6 entries, on the
printed register and every CSV row. Adding Delta5142 with 4
decisions on sample B (restore, cancel, restore, cancel) makes
counts 1/2/3/4 and the even median (2+3)/2 = 2.50 beside 10
entries. An empty register is undefined, never 0, CSV header
only.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.importers import parse_csv
from labelward.pages.sample_cancellations_print import (
    median_sample_cancellation_decisions_per_actor,
)
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class SampleCancellationMedianDecisionsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\nt-1,one\nt-2,two\nt-3,three\nt-4,four\n", LABELS)
        assert not result["errors"], result["errors"]
        batch_id, _ = self.store.create_batch_from_import(
            "Sample cancellation median5142", "classification", LABELS, "csv", result
        )
        self.batch = int(batch_id)
        sara, _ = self.store.add_labeler("Sara5142")
        omar, _ = self.store.add_labeler("Omar5142")
        outcome = self.store.assign_batch(self.batch, [sara["id"], omar["id"]], 4)
        self.assertEqual(outcome["created"], 8)
        for labeler in (sara, omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                if assignment["batch_id"] == self.batch:
                    self.store.submit(
                        assignment["id"],
                        [{"label": "positive", "bbox": None, "coord": None}],
                    )
        self.sample_a = int(
            self.store.draw_review_sample(self.batch, "2", "5142", "95", "Lead")["id"]
        )
        self.sample_b = int(
            self.store.draw_review_sample(self.batch, "2", "5143", "95", "Lead")["id"]
        )
        self.sample_c = int(
            self.store.draw_review_sample(self.batch, "2", "5144", "95", "Lead")["id"]
        )

    def tearDown(self) -> None:
        self.day.close()

    def _csv_rows(self) -> list[list[str]]:
        status, raw = self.day.get(f"/batch/{self.batch}/sample-cancellations.csv")
        self.assertEqual(status, 200)
        return list(csv.reader(io.StringIO(raw)))

    def test_empty_undefined(self) -> None:
        status, sheet = self.day.get(f"/batch/{self.batch}/sample-cancellations/print")
        self.assertEqual(status, 200)
        self.assertIn(
            "Median sample cancellation and restoration decisions per actor: undefined",
            sheet,
        )
        rows = self._csv_rows()
        self.assertEqual(
            rows,
            [
                [
                    "action",
                    "detail",
                    "by",
                    "when",
                    "median_sample_cancellation_decisions_per_actor",
                ]
            ],
        )

    def test_median_odd_then_even(self) -> None:
        store = self.store
        store.set_review_sample_status(
            self.batch, self.sample_a, "cancelled", "Alpha5142", "wrong seed"
        )
        store.set_review_sample_status(
            self.batch, self.sample_a, "active", "Alpha5142", ""
        )
        store.set_review_sample_status(
            self.batch, self.sample_a, "cancelled", "Alpha5142", "still wrong"
        )
        store.set_review_sample_status(
            self.batch, self.sample_b, "cancelled", "Beta5142", "superseded"
        )
        store.set_review_sample_status(
            self.batch, self.sample_c, "cancelled", "Gamma5142", "duplicate"
        )
        store.set_review_sample_status(
            self.batch, self.sample_c, "active", "Gamma5142", ""
        )

        status, sheet = self.day.get(f"/batch/{self.batch}/sample-cancellations/print")
        self.assertEqual(status, 200)
        self.assertIn("Sample cancellations and restorations 6", sheet)
        self.assertIn("Cancelled 4", sheet)
        self.assertIn("Restored 2", sheet)
        self.assertIn(
            "Median sample cancellation and restoration decisions per actor: 2.00",
            sheet,
        )
        rows = self._csv_rows()
        self.assertEqual(rows[0][-1], "median_sample_cancellation_decisions_per_actor")
        self.assertEqual([r[-1] for r in rows[1:]], ["2.00"] * 6)

        for status_value, reason in (
            ("active", ""),
            ("cancelled", "again"),
            ("active", ""),
            ("cancelled", "final"),
        ):
            store.set_review_sample_status(
                self.batch, self.sample_b, status_value, "Delta5142", reason
            )

        status, sheet = self.day.get(f"/batch/{self.batch}/sample-cancellations/print")
        self.assertEqual(status, 200)
        self.assertIn("Sample cancellations and restorations 10", sheet)
        self.assertIn("Cancelled 6", sheet)
        self.assertIn("Restored 4", sheet)
        self.assertIn(
            "Median sample cancellation and restoration decisions per actor: 2.50",
            sheet,
        )
        rows = self._csv_rows()
        self.assertEqual([r[-1] for r in rows[1:]], ["2.50"] * 10)

    def test_unit_unrecorded_actor_outside(self) -> None:
        def entry(actor: str | None) -> dict[str, object]:
            return {"actor": actor}

        self.assertIsNone(median_sample_cancellation_decisions_per_actor([]))
        self.assertIsNone(
            median_sample_cancellation_decisions_per_actor([entry(None), entry("  ")])
        )
        self.assertEqual(
            median_sample_cancellation_decisions_per_actor(
                [entry("Alpha5142"), entry("Alpha5142"), entry(None)]
            ),
            Fraction(2),
        )


if __name__ == "__main__":
    unittest.main()
