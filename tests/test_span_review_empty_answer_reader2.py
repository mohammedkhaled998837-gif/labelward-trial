"""A span answer against no spans is a differing span set.

Hand expectation first, counted before running: three imported
tasks, two labelers each. Task 1: Sara marks positive[0,5], Omar
answers the label positive with no span at all -- their span sets
differ (one span against none, the same unmatched span the span
agreement counts), so task 1 is a span-review candidate and the
lead can queue it, with Omar shown as having no spans. Task 2:
both answer the label only, no spans either side -- sets are
equal (both empty), not a candidate. Task 3: both mark the same
positive[0,5] -- equal, not a candidate. So exactly 1 candidate,
task 1, and queueing it records 1 open entry.
"""

import json
import unittest

from labelward.import_label_studio import parse_label_studio
from labelward.store import Store

LABELS = ["positive", "negative"]


def span_ann(name: str, label: str) -> dict[str, object]:
    return {
        "completed_by_name": name,
        "result": [
            {
                "type": "labels",
                "value": {"labels": [label], "start": 0, "end": 5, "text": "hello"},
            }
        ],
    }


def label_ann(name: str, label: str) -> dict[str, object]:
    return {
        "completed_by_name": name,
        "result": [{"type": "choices", "value": {"choices": [label]}}],
    }


class SpanReviewEmptyAnswerTest(unittest.TestCase):
    def test_span_against_no_spans_can_enter_review_queue(self) -> None:
        store = Store(":memory:")
        tasks = [
            {
                "id": 1,
                "data": {"text": "hello world"},
                "annotations": [
                    span_ann("Sara", "positive"),
                    label_ann("Omar", "positive"),
                ],
            },
            {
                "id": 2,
                "data": {"text": "hello again"},
                "annotations": [
                    label_ann("Sara", "positive"),
                    label_ann("Omar", "negative"),
                ],
            },
            {
                "id": 3,
                "data": {"text": "hello once more"},
                "annotations": [
                    span_ann("Sara", "positive"),
                    span_ann("Omar", "positive"),
                ],
            },
        ]
        result = parse_label_studio(json.dumps(tasks), LABELS)
        self.assertFalse(result["errors"], result["errors"])
        batch_id, _ = store.create_batch_from_import(
            "span-week", "classification", LABELS, "label_studio", result
        )
        assert isinstance(batch_id, int)
        items = store.list_items(batch_id)
        report = store.span_review(batch_id)
        self.assertEqual([c["item_id"] for c in report["candidates"]], [items[0]["id"]])
        self.assertIn("Omar: no spans", report["candidates"][0]["answers"])
        entry_id = store.add_span_review_item(
            batch_id,
            items[0]["id"],
            "Mona",
            "2026-12-02",
            "one span against none",
            "open",
            "QA lead",
        )
        self.assertGreater(entry_id, 0)
        self.assertEqual(len(store.span_review(batch_id)["rows"]), 1)
        store.close()


if __name__ == "__main__":
    unittest.main()
