"""Text span agreement: exact and partial matching per pair/labeler.

Worked example (written before the code):
Task 1: Sara pos[0,5], neg[10,15]; Omar pos[0,5], neg[12,17].
Task 2: Sara pos[0,4], pos[20,24]; Omar pos[2,6], neg[20,24].
Exact = 1 (pos[0,5]). Partial credit = 3/7 (neg overlap 3, union 7)
+ 1/3 (pos overlap 2, union 6) = 16/21. Unmatched 1 each side
(pos[20,24] vs neg[20,24]: same offsets, different label, no match).
Spans 4 vs 4: exact rate 2/8 = 0.2500, credited rate
2*(1+16/21)/8 = 37/84 = 0.4405, per-labeler share 37/84 each.
No threshold: partial credit is overlap/union, stated in README.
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


class SpanAgreementUnitTest(unittest.TestCase):
    def test_hand_calculated_pair(self) -> None:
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
        self.assertEqual(row["tasks_compared"], 2)
        self.assertEqual(len(row["pairs"]), 1)
        pair = row["pairs"][0]
        self.assertEqual((pair["labeler_a"], pair["labeler_b"]), ("Omar", "Sara"))
        self.assertEqual((pair["spans_a"], pair["spans_b"]), (4, 4))
        self.assertEqual(pair["exact"], 1)
        self.assertEqual(pair["partial_pairs"], 2)
        self.assertAlmostEqual(pair["partial_credit"], 16 / 21)
        self.assertEqual((pair["unmatched_a"], pair["unmatched_b"]), (1, 1))
        self.assertAlmostEqual(pair["exact_rate"] or 0, 0.25)
        self.assertAlmostEqual(pair["credited_rate"] or 0, 37 / 84)
        shares = {p["name"]: p for p in row["per_labeler"]}
        self.assertEqual(set(shares), {"Sara", "Omar"})
        for name in ("Sara", "Omar"):
            self.assertEqual(shares[name]["spans"], 4)
            self.assertEqual(shares[name]["unmatched"], 1)
            self.assertAlmostEqual(shares[name]["credited_share"] or 0, 37 / 84)

    def test_no_spans_no_rows_and_zero_length_exact_only(self) -> None:
        empty = span_agreement([("Sara", [], "Omar", [])])
        self.assertEqual(empty["tasks_compared"], 0)
        self.assertEqual(empty["pairs"], [])
        row = span_agreement(
            [("Sara", [("positive", 3, 3)], "Omar", [("positive", 4, 4)])]
        )
        pair = row["pairs"][0]
        self.assertEqual(pair["exact"], 0)
        self.assertEqual(pair["partial_pairs"], 0)
        self.assertEqual((pair["unmatched_a"], pair["unmatched_b"]), (1, 1))


class SpanAgreementWeekTest(unittest.TestCase):
    """Customer path: import span file, agreement screen, export."""

    def setUp(self) -> None:
        self.day = HttpDay()

    def tearDown(self) -> None:
        self.day.close()

    def test_import_screen_and_quality_export(self) -> None:
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "span-week",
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
        batches = self.day.store.list_batches()
        self.assertEqual(len(batches), 1)
        batch_id = batches[0]["id"]

        quality = self.day.store.quality(batch_id)
        spans = quality["original"]["span_agreement"]
        self.assertEqual(spans["tasks_compared"], 2)
        self.assertEqual(spans["pairs"][0]["exact"], 1)
        self.assertAlmostEqual(spans["pairs"][0]["credited_rate"] or 0, 37 / 84)

        status, page = self.day.get(f"/batch/{batch_id}/disagreements")
        self.assertEqual(status, 200)
        self.assertIn("Text span agreement", page)
        self.assertIn("exact 1", page)
        self.assertIn("0.4405", page)
        self.assertIn("Sara", page)
        self.assertIn("Omar", page)

        report = quality_report(self.day.store, batch_id).decode()
        self.assertIn("Text span agreement", report)
        self.assertIn("exact 1", report)
        self.assertIn("0.4405", report)
        payload = json.loads(quality_report_json(self.day.store, batch_id))
        exported = payload["agreement_original"]["span_agreement"]
        self.assertEqual(exported["tasks_compared"], 2)
        self.assertEqual(exported["pairs"][0]["partial_pairs"], 2)
        self.assertAlmostEqual(
            exported["pairs"][0]["partial_credit"], 16 / 21, places=6
        )


if __name__ == "__main__":
    unittest.main()
