"""Median credited rate across span labeler pairs.

Worked example (written before the code): three pairs with credited
rates 1.0000 (identical spans), 0.0000 (disjoint same-label spans)
and 1/3 (overlap 5 of union 15, credited 2*(1/3)/2), so the median
pair credited rate is 1/3 = 0.3333. Two pairs at 1 and 0 give the
even median 0.5000. No compared pair is undefined, never zero.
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


def span(start: int, end: int) -> ResultEntry:
    return {
        "type": "labels",
        "value": {"labels": ["positive"], "start": start, "end": end, "text": "x"},
    }


def ann(name: str, start: int, end: int) -> AnnotationRecord:
    return {"completed_by_name": name, "result": [span(start, end)]}


TASKS: list[TaskRecord] = [
    {
        "id": 1,
        "data": {"text": "0123456789abcdefghij"},
        "annotations": [ann("Sara", 0, 10), ann("Omar", 0, 10), ann("Mona", 5, 15)],
    }
]


class SpanMedianCreditedUnitTest(unittest.TestCase):
    def test_worked_example(self) -> None:
        row = span_agreement(
            [
                ("Sara", [("positive", 0, 10)], "Omar", [("positive", 0, 10)]),
                ("Sara", [("positive", 0, 10)], "Karl", [("positive", 20, 30)]),
                ("Omar", [("positive", 0, 10)], "Mona", [("positive", 5, 15)]),
            ]
        )
        rates = sorted(p["credited_rate"] or 0 for p in row["pairs"])
        self.assertEqual(len(rates), 3)
        self.assertAlmostEqual(rates[0], 0.0)
        self.assertAlmostEqual(rates[1], 1 / 3)
        self.assertAlmostEqual(rates[2], 1.0)
        self.assertAlmostEqual(row["median_credited_rate"] or 0, 1 / 3)

    def test_even_and_empty(self) -> None:
        even = span_agreement(
            [
                ("Sara", [("positive", 0, 10)], "Omar", [("positive", 0, 10)]),
                ("Sara", [("positive", 0, 10)], "Karl", [("positive", 20, 30)]),
            ]
        )
        self.assertAlmostEqual(even["median_credited_rate"] or 0, 0.5)
        empty = span_agreement([("Sara", [], "Omar", [])])
        self.assertIsNone(empty["median_credited_rate"])


class SpanMedianCreditedScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()

    def tearDown(self) -> None:
        self.day.close()

    def test_screen_print_report_and_json(self) -> None:
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "span-median",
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
        self.assertIn("Median credited rate", " ".join(page.split()))
        self.assertIn("0.3333", page)

        status, printed = self.day.get(f"/batch/{batch_id}/disagreements/print")
        self.assertEqual(status, 200)
        self.assertIn("Median credited rate", " ".join(printed.split()))
        self.assertIn("0.3333", printed)

        report = quality_report(self.day.store, batch_id).decode()
        self.assertIn(
            "median credited rate = middle pair credited rate, "
            "NIST/SEMATECH e-Handbook 1.3.5.1): 0.3333",
            report,
        )
        payload = json.loads(quality_report_json(self.day.store, batch_id))
        exported = payload["agreement_original"]["span_agreement"]
        self.assertAlmostEqual(exported["median_credited_rate"], 1 / 3, places=6)


if __name__ == "__main__":
    unittest.main()
