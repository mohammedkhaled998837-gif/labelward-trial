"""Median client feedback decisions per actor across batches.

Hand first: Lead5328 records 3 client feedback decisions across
Alpha5328 and Beta5328, Dana5328 records 2 and Mona5328 records
1; counts sorted 1/2/3, median 2.00 beside Decisions 6 on the
printable register and every CSV row. Adding Delta5328 with 4
decisions makes counts 1/2/3/4, even median (2 + 3) / 2 = 2.50
beside Decisions 10. A decision with no recorded actor stays
outside, an actor with no recorded decision is not invented as a
zero, and with no named actor the median is undefined, never 0.
Unit counts 7/1/7/12 sort to 1/7/7/12, median 7.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.import_csv import parse_csv
from labelward.pages.client_feedback_decisions_print import (
    median_all_client_feedback_decisions_per_actor,
)
from labelward.store_client_feedback import FeedbackDecisionRow
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def entries(counts: dict[str, int]) -> list[FeedbackDecisionRow]:
    return [
        {
            "batch_name": "Batch5328",
            "reference": "CF-5328",
            "old_value": "open",
            "new_value": "withdrawn",
            "reason": "sent in error",
            "actor": actor,
            "created_at": "2027-02-01T00:00:00+00:00",
        }
        for actor, count in counts.items()
        for _ in range(count)
    ]


class AllClientFeedbackMedianActor5328Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def batch(self, name: str, actors: list[str]) -> None:
        result = parse_csv("id,text\nt-1,one\nt-2,two\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        if not actors:
            return
        item = self.store.add_client_feedback(
            batch_id,
            "CF-5328",
            "2027-01-15",
            "two labels wrong",
            "major",
            "open",
            "QA lead",
        )
        for step, actor in enumerate(actors):
            if step % 2 == 0:
                self.store.withdraw_client_feedback(
                    batch_id, item, "sent in error", actor
                )
            else:
                self.store.restore_client_feedback(
                    batch_id, item, "client resent it", actor
                )

    def csv_rows(self) -> list[list[str]]:
        status, raw = self.day.get("/client-feedback/decisions.csv")
        self.assertEqual(status, 200)
        return list(csv.reader(io.StringIO(raw)))

    def test_median_beside_register_and_csv(self) -> None:
        self.assertIsNone(median_all_client_feedback_decisions_per_actor([]))
        self.assertIsNone(
            median_all_client_feedback_decisions_per_actor(entries({"": 3, "   ": 2}))
        )
        self.assertEqual(
            median_all_client_feedback_decisions_per_actor(
                entries({"A5328": 7, "B5328": 1, "C5328": 7, "D5328": 12, "": 5})
            ),
            Fraction(7),
        )

        status, sheet = self.day.get("/client-feedback/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn(
            "Median client feedback decisions per actor across batches: undefined",
            sheet,
        )
        self.assertEqual(
            self.csv_rows(),
            [
                [
                    "action",
                    "batch",
                    "reference",
                    "old_value",
                    "new_value",
                    "reason",
                    "by",
                    "when",
                    "median_client_feedback_decisions_per_batch",
                    "median_all_client_feedback_decisions_per_actor",
                ]
            ],
        )

        self.batch(
            "Alpha5328",
            ["Lead5328", "Dana5328", "Lead5328", "Dana5328"],
        )
        self.batch("Beta5328", ["Lead5328", "Mona5328"])
        self.batch("Quiet5328", [])
        status, sheet = self.day.get("/client-feedback/decisions/print")
        self.assertIn("Decisions 6", sheet)
        self.assertIn(
            "Median client feedback decisions per actor across batches: 2.00",
            sheet,
        )
        rows = self.csv_rows()
        self.assertEqual(len(rows), 7)
        self.assertEqual([row[-1] for row in rows[1:]], ["2.00"] * 6)

        self.batch("Gamma5328", ["Delta5328"] * 4)
        status, sheet = self.day.get("/client-feedback/decisions/print")
        self.assertIn("Decisions 10", sheet)
        self.assertIn(
            "Median client feedback decisions per actor across batches: 2.50",
            sheet,
        )
        rows = self.csv_rows()
        self.assertEqual([row[-1] for row in rows[1:]], ["2.50"] * 10)


if __name__ == "__main__":
    unittest.main()
