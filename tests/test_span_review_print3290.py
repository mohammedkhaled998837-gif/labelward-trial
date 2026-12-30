"""Printable span review sheet, hand-calculated first.

t1 Sara pos[0,5] neg[10,15] vs Omar pos[0,5] neg[12,17] differs;
t2 both pos[0,4] identical; t3 Sara only; t4 Sara pos[0,4] vs Omar
neg[0,4] differs. Candidates = t1, t4. Assign t1 open to =Mona,
t4 done by Lina, and t1 also to Rana then withdraw Rana's entry:
standing 2, open 1, done 1, withdrawn 1, done share 50.00%, open
items [1], open by reviewer =Mona 1. The print sheet reads the
same report as the screen and CSV: header + 3 CSV rows, '=Mona
escaped, percent 50.00 on every row. Empty batch: share undefined
and no entries. Unknown batch 404. No form on the print sheet.
"""

import csv
import io
import json
import unittest
from typing import TypedDict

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


class SpanReviewPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "=span-print",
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

    def test_print_sheet_matches_screen_and_csv(self) -> None:
        store, batch_id, items = self.store, self.batch_id, self.items
        store.add_span_review_item(
            batch_id,
            items["1"],
            "=Mona",
            "2027-01-10",
            "check negative boundary",
            "open",
            "QA lead",
        )
        store.add_span_review_item(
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
        withdrawn = store.add_span_review_item(
            batch_id,
            items["1"],
            "Rana",
            "2027-01-10",
            "second look",
            "open",
            "QA lead",
        )
        store.withdraw_span_review_item(batch_id, withdrawn, "duplicate", "QA lead")
        report = store.span_review(batch_id)
        self.assertEqual(
            (report["standing"], report["open"], report["done"], report["withdrawn"]),
            (2, 1, 1, 1),
        )
        self.assertEqual(str(report["percent_done"]), "50.00")

        status, screen = self.day.get(f"/batch/{batch_id}/span-review")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{batch_id}/span-review/print", screen)

        status, page = self.day.get(f"/batch/{batch_id}/span-review/print")
        self.assertEqual(status, 200)
        self.assertIn("Span review sheet", page)
        self.assertIn("=span-print", page)
        self.assertIn("50.00%", page)
        self.assertIn("=Mona", page)
        self.assertIn("Lina", page)
        self.assertIn("Rana", page)
        self.assertIn("withdrawn", page)
        self.assertIn("negative stands", page)
        self.assertIn("Prepared by", page)
        for tag in ("<form", "<input", "<button", "<select"):
            self.assertNotIn(tag, page)

        status, raw = self.day.get(f"/batch/{batch_id}/span-review.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 4)
        self.assertIn("'=Mona", [c for r in rows for c in r])
        self.assertTrue(all(row[-2] == "50.00" for row in rows[1:]))
        self.assertTrue(all(row[-1] == "2.0" for row in rows[1:]))

    def test_empty_and_unknown(self) -> None:
        status, page = self.day.get(f"/batch/{self.batch_id}/span-review/print")
        self.assertEqual(status, 200)
        self.assertIn("undefined", page)
        self.assertIn("No span review assigned yet", page)
        self.assertNotIn("<form", page)
        status, _ = self.day.get("/batch/999999/span-review/print")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
