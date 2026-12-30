"""Exact-span Jaccard beside exact rate in span agreement.

Worked example (written before the code): spans 4 vs 4 with exact 1
(the span_agreement2882 example) gives Jaccard 1/(4+4-1) = 1/7 =
0.1429 beside exact rate 2/8 = 0.2500. Identical span sets give
1.0000, no exact match gives a real 0.0000, and one side with no
spans gives a real 0.0000. No pass/fail band.
"""

import json
import unittest
from typing import TypedDict

from labelward.export_quality import quality_report, quality_report_json
from labelward.span_agreement import span_agreement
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
        "data": {"text": "0123456789abcdefghijklmnop"},
        "annotations": [
            ann("Sara", [span("positive", 0, 4), span("positive", 20, 24)]),
            ann("Omar", [span("positive", 2, 6), span("negative", 20, 24)]),
        ],
    },
]


class SpanJaccardUnitTest(unittest.TestCase):
    def test_worked_example(self) -> None:
        row = span_agreement(
            [
                (
                    "Sara",
                    [("positive", 0, 5), ("negative", 10, 15)],
                    "Omar",
                    [("positive", 0, 5), ("negative", 12, 17)],
                ),
                (
                    "Sara",
                    [("positive", 0, 4), ("positive", 20, 24)],
                    "Omar",
                    [("positive", 2, 6), ("negative", 20, 24)],
                ),
            ]
        )
        pair = row["pairs"][0]
        self.assertEqual(pair["exact"], 1)
        self.assertAlmostEqual(pair["exact_jaccard"] or 0, 1 / 7)
        self.assertAlmostEqual(pair["exact_rate"] or 0, 0.25)

    def test_identical_disjoint_and_one_side_empty(self) -> None:
        identical = span_agreement(
            [
                (
                    "Sara",
                    [("positive", 0, 5), ("negative", 10, 15)],
                    "Omar",
                    [("positive", 0, 5), ("negative", 10, 15)],
                )
            ]
        )
        self.assertEqual(identical["pairs"][0]["exact_jaccard"], 1.0)
        disjoint = span_agreement(
            [("Sara", [("positive", 0, 5)], "Omar", [("positive", 6, 9)])]
        )
        self.assertEqual(disjoint["pairs"][0]["exact_jaccard"], 0.0)
        one_side = span_agreement(
            [("Sara", [("positive", 0, 5), ("negative", 6, 9)], "Omar", [])]
        )
        self.assertEqual(one_side["pairs"][0]["exact_jaccard"], 0.0)


class SpanJaccardScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()

    def tearDown(self) -> None:
        self.day.close()

    def test_screen_report_and_json(self) -> None:
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "span-jaccard",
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
        batch_id = self.day.store.list_batches()[0]["id"]

        status, page = self.day.get(f"/batch/{batch_id}/disagreements")
        self.assertEqual(status, 200)
        self.assertIn("Exact Jaccard", page)
        self.assertIn("0.1429", page)

        report = quality_report(self.day.store, batch_id).decode()
        self.assertIn("exact Jaccard 0.1429", report)
        payload = json.loads(quality_report_json(self.day.store, batch_id))
        exported = payload["agreement_original"]["span_agreement"]
        self.assertAlmostEqual(exported["pairs"][0]["exact_jaccard"], 1 / 7, places=6)


if __name__ == "__main__":
    unittest.main()
