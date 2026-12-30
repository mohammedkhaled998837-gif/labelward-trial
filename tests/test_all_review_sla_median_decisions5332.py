"""Median review turnaround decisions per actor across batches.

Hand first: Lead5332 3 recorded decisions across two batches,
Dana5332 2, Mona5332 1; sorted 1/2/3 median 2.00 beside
Decisions 6. Karl5332 4 makes sorted 1/2/3/4 median 2.50
beside Decisions 10. Empty undefined, CSV header only with
the new last column. A decision with no recorded actor, or a
blank one, stays outside rather than being invented as a
named actor.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.import_csv import parse_csv
from labelward.pages.review_sla_decisions_print import (
    median_all_review_sla_decisions_per_actor,
)
from labelward.store_review_sla import ReviewSlaDecisionRow3973
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def decision(actor: str) -> ReviewSlaDecisionRow3973:
    return {
        "action": "withdrawn",
        "subject": "target",
        "batch_name": "Alpha5332",
        "detail": "client contract",
        "old_value": "standing",
        "new_value": "withdrawn",
        "reason": "plan dropped",
        "actor": actor,
        "created_at": "2027-02-01T00:00:00+00:00",
    }


class AllReviewSlaMedian5332Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def batch(self, name: str, actor: str, decisions: int) -> None:
        result = parse_csv("id,text\nt-1,one\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        target_id = self.store.add_review_sla_target(
            batch_id, "3", "client contract", actor, "2027-02-01", actor
        )
        for step in range(decisions):
            if step % 2 == 0:
                self.store.withdraw_review_sla_target(
                    batch_id, target_id, "plan dropped", actor
                )
            else:
                self.store.restore_review_sla_target(
                    batch_id, target_id, "plan confirmed", actor
                )

    def test_median_beside_counts_and_csv(self) -> None:
        self.assertIsNone(median_all_review_sla_decisions_per_actor([]))
        self.assertIsNone(
            median_all_review_sla_decisions_per_actor([decision(""), decision("  ")])
        )
        self.assertEqual(
            median_all_review_sla_decisions_per_actor(
                [decision(" A "), decision("A"), decision("B"), decision("")]
            ),
            Fraction(3, 2),
        )
        status, sheet = self.day.get("/review-sla/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn(
            "Median review turnaround decisions per actor across batches: undefined",
            sheet,
        )
        status, raw = self.day.get("/review-sla/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows,
            [
                [
                    "action",
                    "batch",
                    "subject",
                    "detail",
                    "old_value",
                    "new_value",
                    "reason",
                    "by",
                    "when",
                    "median_review_sla_decisions_per_batch",
                    "median_all_review_sla_decisions_per_actor",
                ]
            ],
        )

        self.batch("One5332", "Lead5332", 2)
        self.batch("Two5332", "Lead5332", 1)
        self.batch("Three5332", "Dana5332", 2)
        self.batch("Four5332", "Mona5332", 1)
        status, sheet = self.day.get("/review-sla/decisions/print")
        self.assertIn("Decisions 6", sheet)
        self.assertIn(
            "Median review turnaround decisions per actor across batches: 2.00",
            sheet,
        )
        status, raw = self.day.get("/review-sla/decisions.csv")
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 7)
        self.assertEqual([row[-1] for row in rows[1:]], ["2.00"] * 6)

        self.batch("Five5332", "Karl5332", 4)
        status, sheet = self.day.get("/review-sla/decisions/print")
        self.assertIn("Decisions 10", sheet)
        self.assertIn(
            "Median review turnaround decisions per actor across batches: 2.50",
            sheet,
        )
        status, raw = self.day.get("/review-sla/decisions.csv")
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual([row[-1] for row in rows[1:]], ["2.50"] * 10)


if __name__ == "__main__":
    unittest.main()
