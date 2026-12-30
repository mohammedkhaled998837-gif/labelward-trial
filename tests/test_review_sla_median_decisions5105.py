"""Median review turnaround decisions per batch beside register.

Hand first: Alpha5105 3 recorded review turnaround decisions,
Beta5105 1, Gamma5105 2, quiet batch none outside; sorted
1/2/3 median 2.00 beside Decisions 6. Delta5105 4 makes
sorted 1/2/3/4 median 2.50 beside Decisions 10. Empty
undefined, CSV header only with new last column. A decision
whose batch is no longer named stays outside rather than
being gathered under an invented batch.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.import_csv import parse_csv
from labelward.pages.review_sla_decisions_print import (
    median_review_sla_decisions_per_batch,
)
from labelward.store_review_sla import ReviewSlaDecisionRow3973
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def decision(batch_name: str) -> ReviewSlaDecisionRow3973:
    return {
        "action": "withdrawn",
        "subject": "target",
        "batch_name": batch_name,
        "detail": "client contract",
        "old_value": "standing",
        "new_value": "withdrawn",
        "reason": "plan dropped",
        "actor": "Lead5105",
        "created_at": "2027-02-01T00:00:00+00:00",
    }


class ReviewSlaMedian5105Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def batch(self, name: str, decisions: int) -> None:
        result = parse_csv("id,text\nt-1,one\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        if decisions == 0:
            return
        target_id = self.store.add_review_sla_target(
            batch_id,
            "3",
            "client contract",
            "Lead5105",
            "2027-02-01",
            "Lead5105",
        )
        for step in range(decisions):
            if step % 2 == 0:
                self.store.withdraw_review_sla_target(
                    batch_id, target_id, "plan dropped", "Lead5105"
                )
            else:
                self.store.restore_review_sla_target(
                    batch_id, target_id, "plan confirmed", "Mona5105"
                )

    def test_median_beside_counts_and_csv(self) -> None:
        self.assertIsNone(median_review_sla_decisions_per_batch([]))
        self.assertIsNone(
            median_review_sla_decisions_per_batch([decision(""), decision("")])
        )
        self.assertEqual(
            median_review_sla_decisions_per_batch(
                [decision("Alpha5105"), decision("Alpha5105"), decision("")]
            ),
            Fraction(2),
        )
        status, sheet = self.day.get("/review-sla/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Median review turnaround decisions per batch: undefined", sheet)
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

        self.batch("Alpha5105", 3)
        self.batch("Beta5105", 1)
        self.batch("Gamma5105", 2)
        self.batch("Quiet5105", 0)
        status, sheet = self.day.get("/review-sla/decisions/print")
        self.assertIn("Decisions 6", sheet)
        self.assertIn("Median review turnaround decisions per batch: 2.00", sheet)
        status, raw = self.day.get("/review-sla/decisions.csv")
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 7)
        self.assertEqual([row[9] for row in rows[1:]], ["2.00"] * 6)
        self.assertEqual([row[-1] for row in rows[1:]], ["3.00"] * 6)

        self.batch("Delta5105", 4)
        status, sheet = self.day.get("/review-sla/decisions/print")
        self.assertIn("Decisions 10", sheet)
        self.assertIn("Median review turnaround decisions per batch: 2.50", sheet)
        status, raw = self.day.get("/review-sla/decisions.csv")
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual([row[9] for row in rows[1:]], ["2.50"] * 10)
        self.assertEqual([row[-1] for row in rows[1:]], ["5.00"] * 10)


if __name__ == "__main__":
    unittest.main()
