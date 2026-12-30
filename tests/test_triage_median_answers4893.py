"""Median answers per blocking disagreement beside the triage count.

Hand-calculated first (sheet 4893): blocking tasks carry 2, 3, and
4 active answers, sorted 2/3/4, so the median is 3.00 answers;
an agreed task stays out. Adjudicating the 4-answer task leaves
2 and 3, median (2+3)/2 = 2.50. No blocking task means the
median is undefined, never zero; no typical answer count is
invented.
"""

import csv
import io
import json
import unittest
from decimal import Decimal
from typing import cast

from tests.http_helper import HttpDay

ANSWERS = {
    "A": ((11, "positive"), (12, "negative")),
    "B": ((11, "positive"), (12, "positive"), (13, "negative")),
    "C": (
        (11, "positive"),
        (12, "positive"),
        (13, "negative"),
        (14, "negative"),
    ),
    "D": ((11, "positive"), (12, "positive")),
}


def median_file() -> bytes:
    tasks = []
    for no, (ext, answers) in enumerate(ANSWERS.items(), start=1):
        tasks.append(
            {
                "id": ext,
                "data": {"text": f"message {ext}"},
                "annotations": [
                    {
                        "id": no * 100 + who,
                        "result": [
                            {
                                "id": f"r{no}-{who}",
                                "from_name": "sentiment",
                                "to_name": "text",
                                "type": "choices",
                                "value": {"choices": [label]},
                            }
                        ],
                        "was_cancelled": False,
                        "completed_by": who,
                    }
                    for who, label in answers
                ],
                "predictions": [],
            }
        )
    return json.dumps(tasks).encode()


class TriageMedianAnswersTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "triage-median-batch",
                "format": "label_studio",
                "task_type": "classification",
                "label_set": "positive\nnegative",
                "encoding": "utf-8",
                "text_field": "text",
                "image_field": "image",
                "label_from_name": "sentiment",
                "date_field": "",
                "annotator_map": "11=Lina\n12=Yara\n13=Mona\n14=Sara",
                "date_order": "unambiguous",
            },
            "batch_file",
            "triage.json",
            median_file(),
        )
        self.assertEqual(status, 303, location)
        self.assertNotIn("err=", location or "")
        self.batch_id = self.store.list_batches()[0]["id"]
        self.items = {
            item["external_id"]: item for item in self.store.list_items(self.batch_id)
        }

    def tearDown(self) -> None:
        self.day.close()

    def test_median_screen_print_csv_and_after_adjudication(self) -> None:
        report = self.store.disagreement_triage(self.batch_id, "oldest")
        self.assertEqual(report["blocking_count"], 3)
        self.assertEqual(report["median_answers"], Decimal("3.00"))

        status, page = self.day.get(f"/batch/{self.batch_id}/triage?order=oldest")
        self.assertEqual(status, 200)
        self.assertIn("median 3.00 active answers", page)

        status, page = self.day.get(f"/batch/{self.batch_id}/triage/print?order=oldest")
        self.assertEqual(status, 200)
        self.assertIn("median 3.00 active answers", page)

        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_id}/triage.csv?order=oldest"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual(len(rows), 3)
        self.assertEqual({row["median_answers"] for row in rows}, {"3.00"})

        status, _, location = self.day.post_form(
            f"/item/{self.items['C']['id']}/adjudicate",
            {
                "final_label": "positive",
                "reason": "Decided.",
                "adjudicator": "QA lead",
            },
            referer=f"/item/{self.items['C']['id']}",
        )
        self.assertEqual(status, 303, location)
        report = self.store.disagreement_triage(self.batch_id, "oldest")
        self.assertEqual(report["blocking_count"], 2)
        self.assertEqual(report["median_answers"], Decimal("2.50"))
        status, page = self.day.get(f"/batch/{self.batch_id}/triage?order=oldest")
        self.assertEqual(status, 200)
        self.assertIn("median 2.50 active answers", page)

    def test_no_blocking_median_is_undefined(self) -> None:
        from labelward.store_quality_types import QualityReportRow
        from labelward.triage import triage_csv, triage_report

        empty = triage_report(cast(QualityReportRow, {"states": []}), "oldest")
        self.assertIsNone(empty["median_answers"])
        self.assertIn("median_answers", triage_csv(empty))


if __name__ == "__main__":
    unittest.main()
