"""Median span review decisions per named batch beside the register.

Worked example first: AlphaWd1261 records three span review
decisions (withdraw, restore, withdraw), GammaWd1261 two
(withdraw, restore), and BetaWd1261 one (withdraw), so the
named-batch counts are 3, 2, and 1; sorted 1/2/3, the median is
2.00 beside Decisions 6. DeltaWd1261 then records four
(withdraw, restore, withdraw, restore), making the counts
4, 3, 2, and 1; sorted 1/2/3/4, the even median is
(2 + 3) / 2 = 2.50 beside Decisions 10. A batch with no recorded
decision is not invented as a zero, and before any decision the
median is undefined and the CSV is header only.
"""

import csv
import io
import json
import unittest
from fractions import Fraction

from labelward.pages.span_review_decisions_print import (
    median_span_review_decisions_per_batch,
)
from labelward.store_span_review import SpanReviewDecisionRow
from tests.http_helper import HttpDay


def entry(batch_name: str) -> SpanReviewDecisionRow:
    return {
        "batch_name": batch_name,
        "task": "1",
        "reviewer": "ReviewerWd1261",
        "old_value": "open",
        "new_value": "withdrawn",
        "reason": "checked",
        "actor": "LeadWd1261",
        "created_at": "2026-12-30T00:00:00+00:00",
    }


TASKS = [
    {
        "id": 1,
        "data": {"text": "0123456789abcdefghij"},
        "annotations": [
            {
                "completed_by_name": "Sara",
                "result": [
                    {
                        "type": "labels",
                        "value": {
                            "labels": ["positive"],
                            "start": 0,
                            "end": 5,
                            "text": "x",
                        },
                    }
                ],
            },
            {
                "completed_by_name": "Omar",
                "result": [
                    {
                        "type": "labels",
                        "value": {
                            "labels": ["positive"],
                            "start": 0,
                            "end": 7,
                            "text": "x",
                        },
                    }
                ],
            },
        ],
    }
]


class SpanReviewMedianDecisionsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def decide(self, name: str, count: int) -> None:
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": name,
                "format": "label_studio",
                "task_type": "classification",
                "label_set": "positive\nnegative",
                "encoding": "utf-8",
                "text_field": "text",
                "image_field": "image",
                "label_from_name": "",
                "date_field": "received_date",
                "annotator_map": "",
                "date_order": "unambiguous",
            },
            "batch_file",
            "spans.json",
            json.dumps(TASKS).replace("0123456789abcdefghij", name).encode(),
        )
        self.assertEqual(status, 303, location)
        self.assertNotIn("err=", location or "")
        batches = [b for b in self.store.list_batches() if b["name"] == name]
        self.assertEqual(len(batches), 1)
        batch_id = batches[0]["id"]
        items = {r["external_id"]: r["id"] for r in self.store.list_items(batch_id)}
        entry_id = self.store.add_span_review_item(
            batch_id,
            items["1"],
            "ReviewerWd1261",
            "2027-02-01",
            "check boundary",
            "open",
            "LeadWd1261",
        )
        for index in range(count):
            if index % 2 == 0:
                self.store.withdraw_span_review_item(
                    batch_id, entry_id, "paused", "LeadWd1261"
                )
            else:
                self.store.restore_span_review_item(
                    batch_id, entry_id, "resumed", "LeadWd1261"
                )

    def test_median_function_hand_counts(self) -> None:
        self.assertIsNone(median_span_review_decisions_per_batch([]))
        entries = [entry("A")] * 3 + [entry("B")] + [entry("C")] * 2
        self.assertEqual(median_span_review_decisions_per_batch(entries), Fraction(2))
        self.assertEqual(
            median_span_review_decisions_per_batch(entries + [entry("D")] * 4),
            Fraction(5, 2),
        )

    def test_median_beside_register_and_csv(self) -> None:
        status, empty = self.day.get("/span-review/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Median span review decisions per batch: undefined", empty)
        status, empty_csv = self.day.get("/span-review/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(empty_csv)))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][-2], "median_span_review_decisions_per_batch")
        self.assertEqual(rows[0][-1], "median_all_span_review_decisions_per_actor")

        self.decide("AlphaWd1261", 3)
        self.decide("GammaWd1261", 2)
        self.decide("BetaWd1261", 1)
        status, sheet = self.day.get("/span-review/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 6", sheet)
        self.assertIn("Median span review decisions per batch: 2.00", sheet)
        status, text = self.day.get("/span-review/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 7)
        self.assertEqual([r[-2] for r in rows[1:]], ["2.00"] * 6)
        # LeadWd1261 recorded all 6: actor median 6.00.
        self.assertEqual([r[-1] for r in rows[1:]], ["6.00"] * 6)

        self.decide("DeltaWd1261", 4)
        status, sheet = self.day.get("/span-review/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 10", sheet)
        self.assertIn("Median span review decisions per batch: 2.50", sheet)
        status, text = self.day.get("/span-review/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 11)
        self.assertEqual([r[-2] for r in rows[1:]], ["2.50"] * 10)
        # LeadWd1261 recorded all 10: actor median 10.00.
        self.assertEqual([r[-1] for r in rows[1:]], ["10.00"] * 10)


if __name__ == "__main__":
    unittest.main()
