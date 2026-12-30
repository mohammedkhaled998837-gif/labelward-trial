"""Printable per-label agreement sheet: same report, clean page.

Hand-calculated first (fixture of the per-label agreement screen):
T1 pos pos pos; T2 pos pos neg; T3 neg neg; T4 pos neg neutral;
T5 pos alone. Included 4, fewer-than-two 1, excluded 0, pairs 10,
same-label pairs 5, overall 0.5000. positive: assignments 6,
tasks touched 3, both 4, mixed 4, rate 0.5000. negative: 4/3/1/4,
rate 0.2000. neutral: 1/1/0/2, rate 0.0000 (a real zero).
=spam unused: 0/0/0/0, rate undefined, never 0. The printed sheet
carries exactly those numbers, no form, and a detection batch is
refused by name like the CSV.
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
    ("T3", [(11, "negative"), (12, "negative")]),
    ("T4", [(11, "positive"), (12, "negative"), (13, "neutral")]),
    ("T5", [(11, "positive")]),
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


class AgreementPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def import_batch(self) -> int:
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "agreement-print-batch",
                "format": "label_studio",
                "task_type": "classification",
                "label_set": "positive\nnegative\nneutral\n=spam",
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
                if b["name"] == "agreement-print-batch"
            )
        )

    def test_printable_sheet_same_numbers_no_form(self) -> None:
        batch_id = self.import_batch()
        status, page = self.day.get(f"/batch/{batch_id}/label-agreement")
        self.assertEqual(status, 200)
        self.assertIn("Printable per-label agreement", page)
        self.assertIn(f"/batch/{batch_id}/label-agreement/print", page)

        status, sheet = self.day.get(f"/batch/{batch_id}/label-agreement/print")
        self.assertEqual(status, 200)
        for text in (
            "Per-label agreement",
            "agreement-print-batch",
            "included",
            ">4<",
            "fewer than two",
            ">1<",
            "Answer pairs",
            ">10<",
            "Same-label pairs",
            ">5<",
            "0.5000",
            "positive",
            ">6<",
            ">3<",
            "negative",
            "0.2000",
            "neutral",
            "0.0000",
            "=spam",
            "undefined",
            "Prepared by / date",
            "Reviewed by / date",
            "@media print",
        ):
            self.assertIn(text, sheet)
        for absent in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(absent, sheet)

        # Same numbers as the CSV of the same report.
        status, raw, _ = self.day.request(
            "GET", f"/batch/{batch_id}/label-agreement.csv"
        )
        self.assertEqual(status, 200)
        rows = {r["label"]: r for r in csv.DictReader(io.StringIO(raw.decode()))}
        self.assertEqual(rows["positive"]["assignments"], "6")
        self.assertEqual(rows["positive"]["rate"], "0.5000")
        self.assertEqual(rows["negative"]["mixed_pairs"], "4")
        self.assertEqual(rows["'=spam"]["rate"], "undefined")

    def test_empty_unknown_and_detection(self) -> None:
        result = parse_csv("id,text\nE1,one\n", ["positive", "negative"])
        batch_id, _ = self.store.create_batch_from_import(
            "empty-agreement", "classification", ["positive", "negative"], "csv", result
        )
        assert isinstance(batch_id, int)
        status, sheet = self.day.get(f"/batch/{batch_id}/label-agreement/print")
        self.assertEqual(status, 200)
        self.assertIn("undefined", sheet)
        self.assertNotIn("<form", sheet)

        # Archived batch prints named archived.
        for item in self.store.list_items(batch_id):
            self.store.exclude_item(item["id"], "client withdrew", "QA lead")
        self.store.archive_batch(batch_id, "QA lead", "finished and filed")
        status, sheet = self.day.get(f"/batch/{batch_id}/label-agreement/print")
        self.assertEqual(status, 200)
        self.assertIn("archived", sheet)
        self.assertIn("undefined", sheet)

        status, _ = self.day.get("/batch/999999/label-agreement/print")
        self.assertEqual(status, 404)

        result = parse_csv("id,text\nD1,one\n", ["positive", "negative"])
        boxes_id, _ = self.store.create_batch_from_import(
            "boxes", "detection", ["positive", "negative"], "csv", result
        )
        assert isinstance(boxes_id, int)
        status, raw, _ = self.day.request(
            "GET", f"/batch/{boxes_id}/label-agreement/print"
        )
        self.assertEqual(status, 400)
        self.assertIn("detection", raw.decode())


if __name__ == "__main__":
    unittest.main()
