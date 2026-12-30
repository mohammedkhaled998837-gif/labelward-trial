"""Printable Fleiss' kappa sheet: same report, clean page.

Hand-calculated first (fixture of the Fleiss screen, labels
positive/negative/=spam): T1 pos pos pos (P=1); T2 pos pos neg
(P=1/3); T3 neg neg neg (P=1); T4 pos neg neg (P=1/3); T5 two
answers and T6 one answer never enter. Included 4,
fewer-than-three 2, excluded 0, assignments 12. Observed
(1+1/3+1+1/3)/4 = 2/3 = 0.6667. positive 6, negative 6,
=spam 0; shares 0.5000/0.5000/0.0000 (a real zero share).
Expected 0.5^2+0.5^2+0 = 0.5000, kappa (2/3-1/2)/(1/2) = 1/3
= 0.3333. The printed sheet carries exactly those numbers, no
form, and a detection batch is refused by name like the CSV.
"""

import csv
import io
import json
import unittest

from labelward.importers import parse_csv
from tests.http_helper import HttpDay

TASKS = [
    ("T1", [(11, "positive"), (12, "positive"), (13, "positive")]),
    ("T2", [(11, "positive"), (12, "positive"), (13, "negative")]),
    ("T3", [(11, "negative"), (12, "negative"), (13, "negative")]),
    ("T4", [(11, "positive"), (12, "negative"), (13, "negative")]),
    ("T5", [(11, "positive"), (12, "negative")]),
    ("T6", [(11, "positive")]),
]


def batch_file() -> bytes:
    records = []
    for no, (task_id, answers) in enumerate(TASKS, start=1):
        records.append(
            {
                "id": task_id,
                "data": {"text": f"message {no}"},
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
    return json.dumps(records).encode()


class FleissPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def import_batch(self) -> int:
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "fleiss-print-batch",
                "format": "label_studio",
                "task_type": "classification",
                "label_set": "positive\nnegative\n=spam",
                "encoding": "utf-8",
                "text_field": "text",
                "image_field": "image",
                "label_from_name": "sentiment",
                "date_field": "",
                "annotator_map": "11=Amina\n12=Bilal\n13=Carmen",
                "date_order": "unambiguous",
            },
            "batch_file",
            "labels.json",
            batch_file(),
        )
        self.assertEqual(status, 303, location)
        self.assertNotIn("err=", location or "")
        return int(
            next(
                b["id"]
                for b in self.store.list_batches()
                if b["name"] == "fleiss-print-batch"
            )
        )

    def test_printable_sheet_same_numbers_no_form(self) -> None:
        batch_id = self.import_batch()
        status, page = self.day.get(f"/batch/{batch_id}/fleiss")
        self.assertEqual(status, 200)
        self.assertIn("Printable Fleiss", page)
        self.assertIn(f"/batch/{batch_id}/fleiss/print", page)

        status, sheet = self.day.get(f"/batch/{batch_id}/fleiss/print")
        self.assertEqual(status, 200)
        for text in (
            "Fleiss' kappa",
            "fleiss-print-batch",
            "1971",
            "included",
            ">4<",
            "fewer than three",
            ">2<",
            "Excluded tasks",
            ">0<",
            "Assignments on included tasks",
            ">12<",
            "Observed agreement",
            "0.6667",
            "Expected agreement",
            "0.5000",
            "0.3333",
            "positive",
            "negative",
            ">6<",
            "=spam",
            "0.0000",
            "Prepared by / date",
            "Reviewed by / date",
            "@media print",
        ):
            self.assertIn(text, sheet)
        for absent in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(absent, sheet)

        # Same numbers as the CSV of the same report.
        status, raw, _ = self.day.request("GET", f"/batch/{batch_id}/fleiss.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        summary = {r["measure"]: r["value"] for r in rows if r["kind"] == "summary"}
        self.assertEqual(summary["included_tasks"], "4")
        self.assertEqual(summary["fewer_than_three"], "2")
        self.assertEqual(summary["assignments"], "12")
        self.assertEqual(summary["observed_agreement"], "0.6667")
        self.assertEqual(summary["expected_agreement"], "0.5000")
        self.assertEqual(summary["fleiss_kappa"], "0.3333")
        labels = {r["measure"]: r for r in rows if r["kind"] == "label"}
        self.assertEqual(labels["positive"]["value"], "6")
        self.assertEqual(labels["positive"]["share"], "0.5000")
        self.assertEqual(labels["'=spam"]["value"], "0")
        self.assertEqual(labels["'=spam"]["share"], "0.0000")

    def test_empty_unknown_and_detection(self) -> None:
        result = parse_csv("id,text\nE1,one\n", ["positive", "negative"])
        batch_id, _ = self.store.create_batch_from_import(
            "empty-fleiss", "classification", ["positive", "negative"], "csv", result
        )
        assert isinstance(batch_id, int)
        status, sheet = self.day.get(f"/batch/{batch_id}/fleiss/print")
        self.assertEqual(status, 200)
        self.assertIn("undefined", sheet)
        self.assertNotIn("<form", sheet)

        # Archived batch prints named archived.
        for item in self.store.list_items(batch_id):
            self.store.exclude_item(item["id"], "client withdrew", "QA lead")
        self.store.archive_batch(batch_id, "QA lead", "finished and filed")
        status, sheet = self.day.get(f"/batch/{batch_id}/fleiss/print")
        self.assertEqual(status, 200)
        self.assertIn("archived", sheet)
        self.assertIn("undefined", sheet)

        status, _ = self.day.get("/batch/999999/fleiss/print")
        self.assertEqual(status, 404)

        result = parse_csv("id,text\nD1,one\n", ["positive", "negative"])
        boxes_id, _ = self.store.create_batch_from_import(
            "boxes", "detection", ["positive", "negative"], "csv", result
        )
        assert isinstance(boxes_id, int)
        status, raw, _ = self.day.request("GET", f"/batch/{boxes_id}/fleiss/print")
        self.assertEqual(status, 400)
        self.assertIn("detection", raw.decode())


if __name__ == "__main__":
    unittest.main()
