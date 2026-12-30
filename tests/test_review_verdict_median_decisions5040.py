"""Median review verdict decisions per batch beside the register.

Hand-calculated first: Alpha5040 records 3 review verdict
decisions (two verdicts recorded, one cleared), Beta5040 records
1, Gamma5040 records 2, and a quiet batch records none and stays
out. Counts sorted 1/2/3, so the median is 2.00 beside Decisions
6 on the printable register and every CSV row. Adding Delta5040
with 4 decisions makes counts 1/2/3/4, median (2+3)/2 = 2.50
beside Decisions 10. Empty is undefined, never 0. Per actor:
Lead5040 3, Mona5040 1, Karim5040 1, Dana5040 1, sorted
1/1/1/3, median 1.00; after Delta5040 Lead5040 7 and the
others 1 each, sorted 1/1/1/7, median still 1.00.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.importers import parse_csv
from labelward.pages.all_review_verdict_decisions_print import (
    median_review_verdict_decisions_per_batch,
    median_review_verdict_decisions_per_batch_text,
)
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class ReviewVerdictMedianDecisionsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def batch_sample(self, name: str) -> tuple[int, int, list[int]]:
        result = parse_csv("id,text\nt-1,one\nt-2,two\nt-3,three\nt-4,four\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        sara, _ = self.store.add_labeler(f"Sara-{name}")
        omar, _ = self.store.add_labeler(f"Omar-{name}")
        self.store.assign_batch(batch_id, [sara["id"], omar["id"]], 4)
        for labeler in (sara, omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                self.store.submit(assignment["id"], [{"label": "positive"}])
        sample = self.store.draw_review_sample(batch_id, "4", "5040", "95", "Lead")
        detail = self.store.get_review_sample(sample["id"])
        assert detail is not None
        item_ids = [item["item_id"] for item in detail["items"]]
        self.assertEqual(len(item_ids), 4)
        return batch_id, sample["id"], item_ids

    def test_median_beside_register(self) -> None:
        status, sheet = self.day.get("/review-verdict-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Median review verdict decisions per batch: undefined", sheet)
        status, raw = self.day.get("/review-verdict-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows,
            [
                [
                    "action",
                    "batch",
                    "detail",
                    "by",
                    "when",
                    "median_review_verdict_decisions_per_batch",
                    "median_all_review_verdict_decisions_per_actor",
                ]
            ],
        )

        batch_a, sample_a, items_a = self.batch_sample("Alpha5040")
        batch_b, sample_b, items_b = self.batch_sample("Beta5040")
        batch_g, sample_g, items_g = self.batch_sample("Gamma5040")
        result = parse_csv("id,text\nt-1,one\n", LABELS)
        self.assertFalse(result["errors"])
        self.store.create_batch_from_import(
            "Quiet5040", "classification", LABELS, "csv", result
        )
        self.store.record_review_verdict(
            batch_a, sample_a, items_a[0], "correct", "Lead5040", ""
        )
        self.store.record_review_verdict(
            batch_a, sample_a, items_a[1], "error", "Mona5040", ""
        )
        self.store.clear_review_verdict(batch_a, sample_a, items_a[1], "Karim5040")
        self.store.record_review_verdict(
            batch_b, sample_b, items_b[0], "correct", "Dana5040", ""
        )
        self.store.record_review_verdict(
            batch_g, sample_g, items_g[0], "correct", "Lead5040", ""
        )
        self.store.record_review_verdict(
            batch_g, sample_g, items_g[1], "correct", "Lead5040", ""
        )

        status, sheet = self.day.get("/review-verdict-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 6", sheet)
        self.assertIn("Median review verdict decisions per batch: 2.00", sheet)
        self.assertIn(
            "Median review verdict decisions per actor across batches: 1.00",
            sheet,
        )
        status, raw = self.day.get("/review-verdict-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 7)
        self.assertEqual([row[5] for row in rows[1:]], ["2.00"] * 6)
        self.assertEqual([row[6] for row in rows[1:]], ["1.00"] * 6)

        batch_d, sample_d, items_d = self.batch_sample("Delta5040")
        for item_id in items_d:
            self.store.record_review_verdict(
                batch_d, sample_d, item_id, "correct", "Lead5040", ""
            )
        status, sheet = self.day.get("/review-verdict-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 10", sheet)
        self.assertIn("Median review verdict decisions per batch: 2.50", sheet)
        self.assertIn(
            "Median review verdict decisions per actor across batches: 1.00",
            sheet,
        )
        status, raw = self.day.get("/review-verdict-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 11)
        self.assertEqual([row[5] for row in rows[1:]], ["2.50"] * 10)
        self.assertEqual([row[6] for row in rows[1:]], ["1.00"] * 10)

    def test_median_unit(self) -> None:
        self.assertIsNone(median_review_verdict_decisions_per_batch([]))
        self.assertEqual(
            median_review_verdict_decisions_per_batch_text([]), "undefined"
        )
        entries = [{"batch_name": name} for name in ("a", "a", "b")]
        self.assertEqual(
            median_review_verdict_decisions_per_batch(entries), Fraction(3, 2)
        )


if __name__ == "__main__":
    unittest.main()
