"""Median recorded review verdicts per named actor in the batch.

Counts first: Alpha5183 records 3 verdicts, Beta5183
records 1 and Gamma5183 records 2, so the counts sorted 1/2/3
give a median of 2.00 beside Review verdicts 6, on the print
sheet and on every CSV row. Delta5183 then records 4 more:
counts 1/2/3/4, even median (2+3)/2 = 2.50 beside Review
verdicts 10. A batch with no verdict at all is undefined, never
zero, and its CSV is header only with the new column last.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.importers import parse_csv
from labelward.pages.review_verdicts_print import (
    median_review_verdicts_per_actor,
)
from labelward.store import Store
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def make_batch(store: Store, name: str) -> int:
    result = parse_csv("id,text\nt-1,one\nt-2,two\nt-3,three\nt-4,four\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    return int(batch_id)


class ReviewVerdictsMedianActorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.main = make_batch(self.store, "Verdicts median main")
        self.companion = make_batch(self.store, "Verdicts median companion")
        sara, _ = self.store.add_labeler("Sara")
        omar, _ = self.store.add_labeler("Omar")
        self.store.assign_batch(self.main, [sara["id"], omar["id"]], 4)
        for labeler in (sara, omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                self.store.submit(assignment["id"], [{"label": "positive"}])
        sample = self.store.draw_review_sample(self.main, "4", "5183", "95", "Lead")
        self.sample_id = sample["id"]
        detail = self.store.get_review_sample(self.sample_id)
        assert detail is not None
        self.items = [item["item_id"] for item in detail["items"]]
        self.assertEqual(len(self.items), 4)
        for index in (0, 1, 2):
            self.verdict(index, "Alpha5183")
        self.verdict(3, "Beta5183")
        for index in (0, 1):
            self.verdict(index, "Gamma5183")

    def verdict(self, index: int, actor: str) -> None:
        self.store.record_review_verdict(
            self.main, self.sample_id, self.items[index], "correct", actor, ""
        )

    def tearDown(self) -> None:
        self.day.close()

    def test_median_beside_register_and_every_csv_row(self) -> None:
        status, sheet = self.day.get(f"/batch/{self.main}/review-verdicts/print")
        self.assertEqual(status, 200)
        self.assertIn("Review verdicts 6", sheet)
        self.assertIn("Median review verdicts per actor: 2.00", sheet)

        status, raw = self.day.get(f"/batch/{self.main}/review-verdicts.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            ["detail", "reviewed_by", "when", "median_review_verdicts_per_actor"],
        )
        self.assertEqual(len(rows), 1 + 6)
        self.assertEqual([row[3] for row in rows[1:]], ["2.00"] * 6)

        for index in (0, 1, 2, 3):
            self.verdict(index, "Delta5183")
        status, sheet = self.day.get(f"/batch/{self.main}/review-verdicts/print")
        self.assertEqual(status, 200)
        self.assertIn("Review verdicts 10", sheet)
        self.assertIn("Median review verdicts per actor: 2.50", sheet)
        status, raw = self.day.get(f"/batch/{self.main}/review-verdicts.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1 + 10)
        self.assertEqual([row[3] for row in rows[1:]], ["2.50"] * 10)

    def test_empty_batch_is_undefined_not_zero(self) -> None:
        status, sheet = self.day.get(f"/batch/{self.companion}/review-verdicts/print")
        self.assertEqual(status, 200)
        self.assertIn("Review verdicts 0", sheet)
        self.assertIn("Median review verdicts per actor: undefined", sheet)
        status, raw = self.day.get(f"/batch/{self.companion}/review-verdicts.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows,
            [["detail", "reviewed_by", "when", "median_review_verdicts_per_actor"]],
        )

    def test_helper_counts_named_actors_only(self) -> None:
        events = (
            [{"actor": "Alpha"}] * 3
            + [{"actor": "Beta"}]
            + [{"actor": "Gamma"}] * 2
            + [{"actor": None}, {"actor": ""}, {"actor": "   "}, {}]
        )
        self.assertEqual(median_review_verdicts_per_actor(events), Fraction(2))
        self.assertIsNone(median_review_verdicts_per_actor([{"actor": None}]))
        self.assertIsNone(median_review_verdicts_per_actor([]))


if __name__ == "__main__":
    unittest.main()
