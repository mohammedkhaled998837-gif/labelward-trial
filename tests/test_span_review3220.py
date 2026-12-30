"""Span review queue: differing span sets assigned to a reviewer.

Hand-calculated first: t1 Sara pos[0,5] neg[10,15] vs Omar pos[0,5]
neg[12,17] differs; t2 both pos[0,4] identical; t3 Sara only; t4
Sara pos[0,4] vs Omar neg[0,4] differs. Candidates = t1, t4 (2).
Assign t1 open to =Mona and t4 done by Lina: standing 2, open 1,
done 1, percent_done 50.00, open items [1]. Correct t1 to done:
percent 100.00. Withdraw t4: standing 1, withdrawn 1; restore:
standing 2 again. Nothing standing means percent undefined.
"""

import csv
import io
import json
import unittest
from collections.abc import Callable
from typing import TypedDict

from labelward.store_common import StoreError
from tests.http_helper import HttpDay


class SpanValue(TypedDict):
    labels: list[str]
    start: int
    end: int
    text: str


class ResultEntry(TypedDict):
    type: str
    value: SpanValue


class AnnotationRecord(TypedDict):
    completed_by_name: str
    result: list[ResultEntry]


class TaskRecord(TypedDict):
    id: int
    data: dict[str, str]
    annotations: list[AnnotationRecord]


def span(label: str, start: int, end: int) -> ResultEntry:
    return {
        "type": "labels",
        "value": {"labels": [label], "start": start, "end": end, "text": "x"},
    }


def ann(name: str, spans: list[ResultEntry]) -> AnnotationRecord:
    return {"completed_by_name": name, "result": spans}


TASKS: list[TaskRecord] = [
    {
        "id": 1,
        "data": {"text": "0123456789abcdefghij"},
        "annotations": [
            ann("Sara", [span("positive", 0, 5), span("negative", 10, 15)]),
            ann("Omar", [span("positive", 0, 5), span("negative", 12, 17)]),
        ],
    },
    {
        "id": 2,
        "data": {"text": "0123456789"},
        "annotations": [
            ann("Sara", [span("positive", 0, 4)]),
            ann("Omar", [span("positive", 0, 4)]),
        ],
    },
    {
        "id": 3,
        "data": {"text": "0123456789"},
        "annotations": [ann("Sara", [span("positive", 0, 4)])],
    },
    {
        "id": 4,
        "data": {"text": "0123456789"},
        "annotations": [
            ann("Sara", [span("positive", 0, 4)]),
            ann("Omar", [span("negative", 0, 4)]),
        ],
    },
]


class SpanReviewTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "span-review",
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
            json.dumps(TASKS).encode(),
        )
        self.assertEqual(status, 303, location)
        self.assertNotIn("err=", location or "")
        batches = self.store.list_batches()
        self.assertEqual(len(batches), 1)
        self.batch_id = batches[0]["id"]
        self.items = {
            r["external_id"]: r["id"] for r in self.store.list_items(self.batch_id)
        }

    def tearDown(self) -> None:
        self.day.close()

    def test_queue_assign_correct_withdraw_screen_csv(self) -> None:
        store, batch_id, items = self.store, self.batch_id, self.items
        report = store.span_review(batch_id)
        self.assertEqual([c["external_id"] for c in report["candidates"]], ["1", "4"])
        self.assertIsNone(report["percent_done"])
        self.assertIn(
            "Sara: negative[10,15], positive[0,5]", report["candidates"][0]["answers"]
        )
        with self.assertRaises(StoreError):
            store.add_span_review_item(
                batch_id,
                items["2"],
                "Mona",
                "2027-01-10",
                "check boundary",
                "open",
                "QA lead",
            )
        with self.assertRaises(StoreError):
            store.add_span_review_item(
                batch_id,
                items["1"],
                "",
                "2027-01-10",
                "check boundary",
                "open",
                "QA lead",
            )
        with self.assertRaises(StoreError):
            store.add_span_review_item(
                batch_id,
                items["1"],
                "Mona",
                "2027-01-10",
                "check boundary",
                "",
                "QA lead",
            )
        with self.assertRaises(StoreError):
            store.add_span_review_item(
                batch_id,
                items["1"],
                "Mona",
                "2027-01-10",
                "check boundary",
                "done",
                "QA lead",
                done_date="2027-01-09",
                done_by="Mona",
                done_note="early",
            )
        first = store.add_span_review_item(
            batch_id,
            items["1"],
            "=Mona",
            "2027-01-10",
            "check negative boundary",
            "open",
            "QA lead",
        )
        with self.assertRaises(StoreError):
            store.add_span_review_item(
                batch_id,
                items["1"],
                "=mona",
                "2027-01-11",
                "again",
                "open",
                "QA lead",
            )
        second = store.add_span_review_item(
            batch_id,
            items["4"],
            "Lina",
            "2027-01-10",
            "check label at same offsets",
            "done",
            "QA lead",
            done_date="2027-01-12",
            done_by="Lina",
            done_note="negative stands",
        )
        report = store.span_review(batch_id)
        self.assertEqual(
            (report["standing"], report["open"], report["done"]), (2, 1, 1)
        )
        self.assertEqual(str(report["percent_done"]), "50.00")
        self.assertEqual(report["open_items"], ["1"])
        self.assertEqual(report["open_by_reviewer"], {"=Mona": 1})
        store.correct_span_review_item(
            batch_id,
            first,
            items["1"],
            "=Mona",
            "2027-01-10",
            "check negative boundary",
            "done",
            "review finished",
            "QA lead",
            done_date="2027-01-13",
            done_by="=Mona",
            done_note="12,17 stands",
        )
        report = store.span_review(batch_id)
        self.assertEqual(str(report["percent_done"]), "100.00")
        store.withdraw_span_review_item(batch_id, second, "duplicate", "QA lead")
        report = store.span_review(batch_id)
        self.assertEqual((report["standing"], report["withdrawn"]), (1, 1))
        with self.assertRaises(StoreError):
            store.correct_span_review_item(
                batch_id,
                second,
                items["4"],
                "Lina",
                "2027-01-10",
                "x",
                "open",
                "x",
                "QA lead",
            )
        store.restore_span_review_item(batch_id, second, "stands", "QA lead")
        self.assertEqual(store.span_review(batch_id)["standing"], 2)
        status, page = self.day.get(f"/batch/{batch_id}/span-review")
        self.assertEqual(status, 200)
        self.assertIn("Span review queue", page)
        self.assertIn("100.00%", page)
        status, raw = self.day.get(f"/batch/{batch_id}/span-review.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertIn("'=Mona", [c for r in rows for c in r])
        self.assertIn("span_review_items", store.BACKUP_TABLES)
        self.assertIn("span_review_history", store.BACKUP_TABLES)

    def test_archived_batch_refuses_span_review_writes(self) -> None:
        store, batch_id, items = self.store, self.batch_id, self.items
        entry = store.add_span_review_item(
            batch_id,
            items["1"],
            "Mona",
            "2027-01-10",
            "check boundary",
            "open",
            "QA lead",
        )
        withdrawn = store.add_span_review_item(
            batch_id,
            items["4"],
            "Lina",
            "2027-01-10",
            "check label",
            "open",
            "QA lead",
        )
        store.withdraw_span_review_item(batch_id, withdrawn, "later", "QA lead")
        store.adjudicate(items["1"], [{"label": "positive"}], "lead call", "QA lead")
        store.adjudicate(items["4"], [{"label": "negative"}], "lead call", "QA lead")
        store.accept_single(items["3"], "QA lead", "single stands")
        store.archive_batch(batch_id, "QA lead", "delivered")
        writes: tuple[Callable[[], object], ...] = (
            lambda: store.add_span_review_item(
                batch_id,
                items["4"],
                "Mona",
                "2027-01-10",
                "x",
                "open",
                "QA lead",
            ),
            lambda: store.correct_span_review_item(
                batch_id,
                entry,
                items["1"],
                "Mona",
                "2027-01-10",
                "x",
                "open",
                "x",
                "QA lead",
            ),
            lambda: store.withdraw_span_review_item(batch_id, entry, "x", "QA lead"),
            lambda: store.restore_span_review_item(batch_id, withdrawn, "x", "QA lead"),
        )
        for write in writes:
            with self.assertRaises(StoreError) as caught:
                write()
            self.assertIn("archived", str(caught.exception))
        report = store.span_review(batch_id)
        self.assertEqual((report["standing"], report["withdrawn"]), (1, 1))
        store.restore_batch(batch_id, "QA lead", "client follow-up")
        store.correct_span_review_item(
            batch_id,
            entry,
            items["1"],
            "Mona",
            "2027-01-10",
            "check boundary again",
            "open",
            "follow-up",
            "QA lead",
        )
        self.assertEqual(
            store.span_review(batch_id)["rows"][0]["note"],
            "check boundary again",
        )


if __name__ == "__main__":
    unittest.main()
