"""Median review-sample decisions per batch beside the register.

Hand-calculated first: Alpha5021 records draw, cancel, restore
(3 decisions), Beta5021 records one draw (1), Gamma5021 records
draw and cancel (2), and Quiet5021 records none and stays out.
Counts sorted 1/2/3, so the median is 2.00 beside Decisions 6
on the printable register and every CSV row. Adding Delta5021
with draw, cancel, restore, and another draw (4) makes counts
1/2/3/4, median (2+3)/2 = 2.50. Empty is undefined, never 0.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.importers import parse_csv
from labelward.pages.all_sample_decisions_print import (
    median_sample_decisions_per_batch,
    median_sample_decisions_per_batch_text,
)
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class SampleMedianDecisionsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def batch(self, name: str, first: str, second: str) -> int:
        result = parse_csv("id,text\nt-1,one\nt-2,two\nt-3,three\nt-4,four\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        labelers = [self.store.add_labeler(n)[0] for n in (first, second)]
        outcome = self.store.assign_batch(batch_id, [x["id"] for x in labelers], 4)
        self.assertEqual(outcome["created"], 8)
        for labeler in labelers:
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                if assignment["batch_id"] == batch_id:
                    self.store.submit(
                        assignment["id"],
                        [{"label": "positive", "bbox": None, "coord": None}],
                    )
        return batch_id

    def draw(self, batch_id: int, seed: str) -> int:
        return int(
            self.store.draw_review_sample(batch_id, "2", seed, "95", "Lead5021")["id"]
        )

    def test_median_beside_register(self) -> None:
        status, sheet = self.day.get("/sample-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Median review-sample decisions per batch: undefined", sheet)
        status, raw = self.day.get("/sample-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows,
            [
                [
                    "batch",
                    "decision",
                    "detail",
                    "by",
                    "when",
                    "median_sample_decisions_per_batch",
                    "median_all_sample_decisions_per_actor",
                ]
            ],
        )

        alpha = self.batch("Alpha5021", "Sara5021", "Omar5021")
        sample_a = self.draw(alpha, "5021")
        self.store.set_review_sample_status(
            alpha, sample_a, "cancelled", "Mona5021", "superseded"
        )
        self.store.set_review_sample_status(alpha, sample_a, "active", "Karim5021", "")
        beta = self.batch("Beta5021", "Lina5021", "Hossam5021")
        self.draw(beta, "5022")
        gamma = self.batch("Gamma5021", "Nadia5021", "Tarek5021")
        sample_g = self.draw(gamma, "5023")
        self.store.set_review_sample_status(
            gamma, sample_g, "cancelled", "Mona5021", "superseded"
        )
        self.batch("Quiet5021", "Rania5021", "Samir5021")

        status, sheet = self.day.get("/sample-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 6 = Drawn 3 + Cancelled 2 + Restored 1", sheet)
        self.assertIn("Median review-sample decisions per batch: 2.00", sheet)
        status, raw = self.day.get("/sample-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 7)
        self.assertEqual(rows[0][-2], "median_sample_decisions_per_batch")
        self.assertEqual([row[5] for row in rows[1:]], ["2.00"] * 6)
        self.assertEqual(rows[0][-1], "median_all_sample_decisions_per_actor")
        self.assertEqual([row[6] for row in rows[1:]], ["2.00"] * 6)

        delta = self.batch("Delta5021", "Hana5021", "Youssef5021")
        sample_d = self.draw(delta, "5024")
        self.store.set_review_sample_status(
            delta, sample_d, "cancelled", "Mona5021", "superseded"
        )
        self.store.set_review_sample_status(delta, sample_d, "active", "Karim5021", "")
        self.draw(delta, "5025")

        status, sheet = self.day.get("/sample-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 10 = Drawn 5 + Cancelled 3 + Restored 2", sheet)
        self.assertIn("Median review-sample decisions per batch: 2.50", sheet)
        status, raw = self.day.get("/sample-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 11)
        self.assertEqual([row[5] for row in rows[1:]], ["2.50"] * 10)
        self.assertEqual([row[6] for row in rows[1:]], ["3.00"] * 10)

    def test_median_unit(self) -> None:
        self.assertIsNone(median_sample_decisions_per_batch([]))
        self.assertEqual(median_sample_decisions_per_batch_text([]), "undefined")
        entries = [{"batch_name": name} for name in ("a", "a", "b")]
        self.assertEqual(median_sample_decisions_per_batch(entries), Fraction(3, 2))


if __name__ == "__main__":
    unittest.main()
