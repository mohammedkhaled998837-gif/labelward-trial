"""Median span review decisions per actor across batches.

Hand-calculated first: Lead5324 records 3 span review decisions
across two batches, Dana5324 records 2, Mona5324 records 1;
named counts sorted 1/2/3, so the median is 2.00 beside
Decisions 6, on the printed register and every CSV row. Adding
Delta5324 with 4 decisions makes counts 1/2/3/4 and the even
median (2+3)/2 = 2.50 beside Decisions 10. An empty register is
undefined, never zero, and its CSV is the header only.
"""

import csv
import io
import json
import unittest
from fractions import Fraction

from labelward.pages.span_review_decisions_print import (
    median_all_span_review_decisions_per_actor,
)
from labelward.store_span_review import SpanReviewDecisionRow
from tests.http_helper import HttpDay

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


def row(actor: str) -> SpanReviewDecisionRow:
    return {
        "batch_name": "Batch5324",
        "task": "1",
        "reviewer": "Reviewer5324",
        "old_value": "open",
        "new_value": "withdrawn",
        "reason": "checked",
        "actor": actor,
        "created_at": "2027-01-01T00:00:00+00:00",
    }


class AllSpanReviewMedianActor5324Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.withdrawn: dict[int, bool] = {}

    def tearDown(self) -> None:
        self.day.close()

    def make_entry(self, name: str) -> tuple[int, int]:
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
        batch_id = int(batches[0]["id"])
        items = {r["external_id"]: r["id"] for r in self.store.list_items(batch_id)}
        entry_id = self.store.add_span_review_item(
            batch_id,
            items["1"],
            "Reviewer5324",
            "2027-02-01",
            "check boundary",
            "open",
            "QA lead",
        )
        return batch_id, int(entry_id)

    def decide(self, batch_id: int, entry_id: int, actor: str) -> None:
        if self.withdrawn.get(entry_id, False):
            self.store.restore_span_review_item(batch_id, entry_id, "resumed", actor)
            self.withdrawn[entry_id] = False
        else:
            self.store.withdraw_span_review_item(batch_id, entry_id, "paused", actor)
            self.withdrawn[entry_id] = True

    def test_median_per_actor_across_batches(self) -> None:
        status, sheet = self.day.get("/span-review/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn(
            "Median span review decisions per actor across batches: undefined",
            sheet,
        )
        status, raw = self.day.get("/span-review/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows,
            [
                [
                    "action",
                    "batch",
                    "task",
                    "reviewer",
                    "old_value",
                    "new_value",
                    "reason",
                    "by",
                    "when",
                    "median_span_review_decisions_per_batch",
                    "median_all_span_review_decisions_per_actor",
                ]
            ],
        )

        alpha, entry_a = self.make_entry("Alpha5324")
        beta, entry_b = self.make_entry("Beta5324")
        self.decide(alpha, entry_a, "Lead5324")
        self.decide(alpha, entry_a, "Lead5324")
        self.decide(beta, entry_b, "Lead5324")
        self.decide(alpha, entry_a, "Dana5324")
        self.decide(beta, entry_b, "Dana5324")
        self.decide(beta, entry_b, "Mona5324")

        status, sheet = self.day.get("/span-review/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 6", sheet)
        self.assertIn(
            "Median span review decisions per actor across batches: 2.00",
            sheet,
        )
        status, raw = self.day.get("/span-review/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 7)
        self.assertEqual([r[-1] for r in rows[1:]], ["2.00"] * 6)

        for _ in range(4):
            self.decide(alpha, entry_a, "Delta5324")
        status, sheet = self.day.get("/span-review/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 10", sheet)
        self.assertIn(
            "Median span review decisions per actor across batches: 2.50",
            sheet,
        )
        status, raw = self.day.get("/span-review/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 11)
        self.assertEqual([r[-1] for r in rows[1:]], ["2.50"] * 10)

    def test_unrecorded_actor_outside(self) -> None:
        entries = (
            [row("A")] * 7
            + [row("B")]
            + [row("C")] * 7
            + [row("D")] * 12
            + [row("")] * 5
            + [row("   ")] * 3
        )
        self.assertEqual(
            median_all_span_review_decisions_per_actor(entries), Fraction(7)
        )
        self.assertIsNone(median_all_span_review_decisions_per_actor([]))
        self.assertIsNone(median_all_span_review_decisions_per_actor([row("  ")]))
        spaced = [row(" A "), row("A"), row("B")]
        self.assertEqual(
            median_all_span_review_decisions_per_actor(spaced), Fraction(3, 2)
        )


if __name__ == "__main__":
    unittest.main()
