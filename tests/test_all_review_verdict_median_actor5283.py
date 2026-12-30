"""Median review verdict decisions per actor across batches.

Hand-calculated first: Lead5283 records 3 review verdict
decisions across two batches (record, record, clear), Dana5283
records 2 and Mona5283 records 1, so the per-actor counts sort
to 1/2/3 and the median is 2.00 beside Decisions 6 on the
printable register and every CSV row. Adding Delta5283 with 4
decisions makes the counts 1/2/3/4 and the even median
(2 + 3) / 2 = 2.50 beside Decisions 10. A decision with no
recorded actor stays outside, an actor with no recorded
decision is not invented as a zero, and with no named actor at
all the median is undefined, never 0. Unit counts 7/1/7/12
sort to 1/7/7/12, median 7.
"""

import csv
import io
import unittest
from fractions import Fraction
from typing import cast

from labelward.importers import parse_csv
from labelward.pages.all_review_verdict_decisions_print import (
    median_all_review_verdict_decisions_per_actor,
)
from labelward.store_review_sample import ReviewVerdictDecisionRow4013
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]
HEADER = [
    "action",
    "batch",
    "detail",
    "by",
    "when",
    "median_review_verdict_decisions_per_batch",
    "median_all_review_verdict_decisions_per_actor",
]


def entries(
    counts: dict[str | None, int],
) -> list[ReviewVerdictDecisionRow4013]:
    rows: list[ReviewVerdictDecisionRow4013] = []
    for actor, count in counts.items():
        for _ in range(count):
            rows.append(
                cast(
                    ReviewVerdictDecisionRow4013,
                    {
                        "kind": "review_verdict",
                        "batch_name": "Batch5283",
                        "detail": "sample 1: correct",
                        "actor": actor,
                        "created_at": "2027-01-01T00:00:00+00:00",
                    },
                )
            )
    return rows


class AllReviewVerdictMedianActor5283Test(unittest.TestCase):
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
        sample = self.store.draw_review_sample(batch_id, "4", "5283", "95", "Lead")
        detail = self.store.get_review_sample(sample["id"])
        assert detail is not None
        item_ids = [item["item_id"] for item in detail["items"]]
        self.assertEqual(len(item_ids), 4)
        return batch_id, sample["id"], item_ids

    def verdict(self, batch_id: int, sample_id: int, item_id: int, actor: str) -> None:
        self.store.record_review_verdict(
            batch_id, sample_id, item_id, "correct", actor, ""
        )

    def test_median_unit_counts(self) -> None:
        self.assertEqual(
            median_all_review_verdict_decisions_per_actor(
                entries({"A5283": 7, "B5283": 1, "C5283": 7, "D5283": 12, None: 5})
            ),
            Fraction(7),
        )
        self.assertEqual(
            median_all_review_verdict_decisions_per_actor(
                entries({"A5283": 3, "B5283": 4})
            ),
            Fraction(7, 2),
        )
        self.assertIsNone(median_all_review_verdict_decisions_per_actor([]))
        self.assertIsNone(
            median_all_review_verdict_decisions_per_actor(entries({None: 2, "  ": 1}))
        )

    def test_median_on_print_and_csv(self) -> None:
        status, sheet = self.day.get("/review-verdict-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn(
            "Median review verdict decisions per actor across batches: undefined",
            sheet,
        )
        status, raw = self.day.get("/review-verdict-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(rows, [HEADER])

        batch_a, sample_a, items_a = self.batch_sample("Alpha5283")
        batch_b, sample_b, items_b = self.batch_sample("Beta5283")
        self.verdict(batch_a, sample_a, items_a[0], "Lead5283")
        self.verdict(batch_a, sample_a, items_a[1], "Lead5283")
        self.verdict(batch_a, sample_a, items_a[2], "Dana5283")
        self.verdict(batch_a, sample_a, items_a[3], "Mona5283")
        self.store.clear_review_verdict(batch_a, sample_a, items_a[0], "Lead5283")
        self.verdict(batch_b, sample_b, items_b[0], "Dana5283")

        status, sheet = self.day.get("/review-verdict-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 6", sheet)
        self.assertIn(
            "Median review verdict decisions per actor across batches: 2.00",
            sheet,
        )
        status, raw = self.day.get("/review-verdict-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(rows[0], HEADER)
        self.assertEqual(len(rows), 7)
        self.assertEqual([row[6] for row in rows[1:]], ["2.00"] * 6)

        self.verdict(batch_b, sample_b, items_b[1], "Delta5283")
        self.verdict(batch_b, sample_b, items_b[2], "Delta5283")
        self.verdict(batch_b, sample_b, items_b[3], "Delta5283")
        self.store.clear_review_verdict(batch_b, sample_b, items_b[1], "Delta5283")

        status, sheet = self.day.get("/review-verdict-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 10", sheet)
        self.assertIn(
            "Median review verdict decisions per actor across batches: 2.50",
            sheet,
        )
        status, raw = self.day.get("/review-verdict-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 11)
        self.assertEqual([row[6] for row in rows[1:]], ["2.50"] * 10)


if __name__ == "__main__":
    unittest.main()
