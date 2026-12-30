"""Median client feedback decisions per batch beside register.

Hand first: Alpha5081 3 recorded client feedback decisions,
Beta5081 1, Gamma5081 2, quiet batch none outside; sorted
1/2/3 median 2.00 beside Decisions 6. Delta5081 4 makes
sorted 1/2/3/4 median 2.50 beside Decisions 10. Empty
undefined, CSV header only with new last column.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from labelward.pages.client_feedback_decisions_print import (
    median_client_feedback_decisions_per_batch,
)
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class ClientFeedbackMedian5081Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def batch(self, name: str, decisions: int) -> None:
        result = parse_csv("id,text\nt-1,one\nt-2,two\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        if decisions == 0:
            return
        item = self.store.add_client_feedback(
            batch_id,
            "CF-5081",
            "2027-01-15",
            "two labels wrong",
            "major",
            "open",
            "QA lead",
        )
        for step in range(decisions):
            if step % 2 == 0:
                self.store.withdraw_client_feedback(
                    batch_id, item, "sent in error", "Mona5081"
                )
            else:
                self.store.restore_client_feedback(
                    batch_id, item, "client resent it", "Omar5081"
                )

    def test_median_beside_counts_and_csv(self) -> None:
        self.assertIsNone(median_client_feedback_decisions_per_batch([]))
        status, sheet = self.day.get("/client-feedback/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Median client feedback decisions per batch: undefined", sheet)
        status, raw = self.day.get("/client-feedback/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows,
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

        self.batch("Alpha5081", 3)
        self.batch("Beta5081", 1)
        self.batch("Gamma5081", 2)
        self.batch("Quiet5081", 0)
        status, sheet = self.day.get("/client-feedback/decisions/print")
        self.assertIn("Decisions 6", sheet)
        self.assertIn("Median client feedback decisions per batch: 2.00", sheet)
        status, raw = self.day.get("/client-feedback/decisions.csv")
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 7)
        self.assertEqual([row[8] for row in rows[1:]], ["2.00"] * 6)
        # Mona5081 decided 4, Omar5081 decided 2: median 3.00.
        self.assertEqual([row[9] for row in rows[1:]], ["3.00"] * 6)

        self.batch("Delta5081", 4)
        status, sheet = self.day.get("/client-feedback/decisions/print")
        self.assertIn("Decisions 10", sheet)
        self.assertIn("Median client feedback decisions per batch: 2.50", sheet)
        status, raw = self.day.get("/client-feedback/decisions.csv")
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual([row[8] for row in rows[1:]], ["2.50"] * 10)
        # Mona5081 decided 6, Omar5081 decided 4: median 5.00.
        self.assertEqual([row[9] for row in rows[1:]], ["5.00"] * 10)


if __name__ == "__main__":
    unittest.main()
