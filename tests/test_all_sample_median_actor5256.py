"""Median review-sample decisions per actor across batches.

Hand-calculated first: Lead5256 draws, cancels and restores a
sample on Alpha5256 (3 decisions), Dana5256 draws on Beta5256
(1), Mona5256 draws and cancels on Gamma5256 (2). Counts 3/1/2
sorted 1/2/3, median 2.00 beside Decisions 6 on the printable
register and every CSV row. Adding Karl5256 with 4 decisions
on Delta5256 (draw, cancel, restore, draw) makes counts
1/2/3/4, median 2.50 beside Decisions 10. Empty register:
undefined, CSV header only. A decision with no recorded actor
stays outside; an actor with no recorded decision is not
invented as a zero.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.importers import parse_csv
from labelward.pages.all_sample_decisions_print import (
    median_all_sample_decisions_per_actor,
    median_all_sample_decisions_per_actor_text,
)
from labelward.store_review_sample import SampleDecisionRow4024
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class AllSampleMedianActor5256Test(unittest.TestCase):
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

    def draw(self, batch_id: int, seed: str, actor: str) -> int:
        return int(
            self.store.draw_review_sample(batch_id, "2", seed, "95", actor)["id"]
        )

    def test_median_edges(self) -> None:
        self.assertIsNone(median_all_sample_decisions_per_actor([]))
        self.assertEqual(median_all_sample_decisions_per_actor_text([]), "undefined")
        actors = (
            ["A"] * 7 + ["B"] + ["C"] * 7 + ["D"] * 12 + ["", "   ", None, None, None]
        )
        entries: list[SampleDecisionRow4024] = [{"actor": actor} for actor in actors]
        self.assertEqual(median_all_sample_decisions_per_actor(entries), Fraction(7))
        odd: list[SampleDecisionRow4024] = [
            {"actor": actor} for actor in (["A"] * 2 + ["B"] * 9 + ["C"] * 4)
        ]
        self.assertEqual(median_all_sample_decisions_per_actor(odd), Fraction(4))
        even: list[SampleDecisionRow4024] = [
            {"actor": actor} for actor in (["A"] * 3 + ["B"] * 4)
        ]
        self.assertEqual(median_all_sample_decisions_per_actor(even), Fraction(7, 2))
        single: list[SampleDecisionRow4024] = [{"actor": "A"}] * 5
        self.assertEqual(median_all_sample_decisions_per_actor(single), Fraction(5))

    def test_median_beside_register_print_csv(self) -> None:
        status, sheet = self.day.get("/sample-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn(
            "Median review-sample decisions per actor across batches: undefined",
            sheet,
        )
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

        alpha = self.batch("Alpha5256", "Sara5256", "Omar5256")
        sample_a = self.draw(alpha, "5256", "Lead5256")
        self.store.set_review_sample_status(
            alpha, sample_a, "cancelled", "Lead5256", "superseded"
        )
        self.store.set_review_sample_status(alpha, sample_a, "active", "Lead5256", "")
        beta = self.batch("Beta5256", "Lina5256", "Hossam5256")
        self.draw(beta, "5257", "Dana5256")
        gamma = self.batch("Gamma5256", "Nadia5256", "Tarek5256")
        sample_g = self.draw(gamma, "5258", "Mona5256")
        self.store.set_review_sample_status(
            gamma, sample_g, "cancelled", "Mona5256", "superseded"
        )

        status, sheet = self.day.get("/sample-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 6", sheet)
        self.assertIn(
            "Median review-sample decisions per actor across batches: 2.00", sheet
        )
        status, raw = self.day.get("/sample-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 7)
        self.assertEqual(rows[0][-1], "median_all_sample_decisions_per_actor")
        self.assertEqual([row[-1] for row in rows[1:]], ["2.00"] * 6)

        delta = self.batch("Delta5256", "Hana5256", "Youssef5256")
        sample_d = self.draw(delta, "5259", "Karl5256")
        self.store.set_review_sample_status(
            delta, sample_d, "cancelled", "Karl5256", "superseded"
        )
        self.store.set_review_sample_status(delta, sample_d, "active", "Karl5256", "")
        self.draw(delta, "5260", "Karl5256")

        status, sheet = self.day.get("/sample-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 10", sheet)
        self.assertIn(
            "Median review-sample decisions per actor across batches: 2.50", sheet
        )
        status, raw = self.day.get("/sample-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual([row[-1] for row in rows[1:]], ["2.50"] * 10)


if __name__ == "__main__":
    unittest.main()
