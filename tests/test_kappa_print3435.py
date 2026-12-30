"""Printable Cohen's kappa pair matrix sheet.

Hand-calculated first (sheet 3435): Amina-=Bilal 4 tasks
(pos,pos)(pos,neg)(neg,neg)(neg,pos): agreed 2/4, raw 0.5000,
marginals 2/2 both, pe 0.5, kappa 0.0000. Amina-Carmen 2 tasks
(pos,pos)(neg,neg): agreed 2/2, raw 1.0000, pe 0.5, kappa 1.0000.
The other four pairs share no finished task: compared 0, raw and
kappa undefined, never 0 or 1. Four labelers make 6 pairs.
"""

import csv
import io
import json
import unittest
from typing import cast

from labelward.importers import parse_csv
from tests.http_helper import HttpDay

TASKS = [
    ("T1", [(11, "positive"), (12, "positive")]),
    ("T2", [(11, "positive"), (12, "negative")]),
    ("T3", [(11, "negative"), (12, "negative")]),
    ("T4", [(11, "negative"), (12, "positive")]),
    ("T5", [(11, "positive"), (13, "positive")]),
    ("T6", [(11, "negative"), (13, "negative")]),
    ("T7", [(14, "positive")]),
]


def pair_file() -> bytes:
    tasks = []
    for no, (task_id, answers) in enumerate(TASKS, start=1):
        tasks.append(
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
    return json.dumps(tasks).encode()


class KappaPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def import_batch(self) -> int:
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "kappa-print-batch",
                "format": "label_studio",
                "task_type": "classification",
                "label_set": "positive\nnegative",
                "encoding": "utf-8",
                "text_field": "text",
                "image_field": "image",
                "label_from_name": "sentiment",
                "date_field": "",
                "annotator_map": "11=Amina\n12==Bilal\n13=Carmen\n14=<Dalia>",
                "date_order": "unambiguous",
            },
            "batch_file",
            "pairs.json",
            pair_file(),
        )
        self.assertEqual(status, 303, location)
        self.assertNotIn("err=", location or "")
        return cast(int, self.store.list_batches()[0]["id"])

    def test_printable_sheet_same_numbers_no_form(self) -> None:
        batch_id = self.import_batch()
        status, page = self.day.get(f"/batch/{batch_id}/pairs")
        self.assertEqual(status, 200)
        self.assertIn("Printable", page)
        self.assertIn(f"/batch/{batch_id}/pairs/print", page)

        status, sheet = self.day.get(f"/batch/{batch_id}/pairs/print")
        self.assertEqual(status, 200)
        for text in (
            "Cohen's kappa",
            "kappa-print-batch",
            "1960",
            "Amina",
            "=Bilal",
            "Carmen",
            "&lt;Dalia&gt;",
            "2/4",
            "0.5000",
            "0.0000",
            "2/2",
            "1.0000",
            "0/0",
            "undefined",
            "Prepared by / date",
            "Reviewed by / date",
            "@media print",
        ):
            self.assertIn(text, sheet)
        self.assertNotIn("<Dalia>", sheet)
        for absent in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(absent, sheet)

        status, raw, _ = self.day.request("GET", f"/batch/{batch_id}/pairs.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual(len(rows), 6)
        by_pair = {(r["labeler_a"], r["labeler_b"]): r for r in rows}
        self.assertEqual(by_pair[("'=Bilal", "Amina")]["cohens_kappa"], "0.0000")
        self.assertEqual(by_pair[("Amina", "Carmen")]["cohens_kappa"], "1.0000")
        self.assertEqual(by_pair[("<Dalia>", "Carmen")]["compared"], "0")
        self.assertEqual(by_pair[("<Dalia>", "Carmen")]["cohens_kappa"], "undefined")

    def test_empty_unknown_and_detection(self) -> None:
        result = parse_csv("id,text\nE1,one\n", ["positive", "negative"])
        batch_id, _ = self.store.create_batch_from_import(
            "empty-kappa", "classification", ["positive", "negative"], "csv", result
        )
        assert isinstance(batch_id, int)
        status, sheet = self.day.get(f"/batch/{batch_id}/pairs/print")
        self.assertEqual(status, 200)
        self.assertIn("Fewer than two labelers", sheet)
        self.assertNotIn("<form", sheet)

        for item in self.store.list_items(batch_id):
            self.store.exclude_item(item["id"], "client withdrew", "QA lead")
        self.store.archive_batch(batch_id, "QA lead", "finished and filed")
        status, sheet = self.day.get(f"/batch/{batch_id}/pairs/print")
        self.assertEqual(status, 200)
        self.assertIn("archived", sheet)

        status, _ = self.day.get("/batch/999999/pairs/print")
        self.assertEqual(status, 404)

        result = parse_csv("id,text\nD1,one\n", ["positive", "negative"])
        boxes_id, _ = self.store.create_batch_from_import(
            "boxes", "detection", ["positive", "negative"], "csv", result
        )
        assert isinstance(boxes_id, int)
        status, raw, _ = self.day.request("GET", f"/batch/{boxes_id}/pairs/print")
        self.assertEqual(status, 400)
        self.assertIn("detection", raw.decode())


if __name__ == "__main__":
    unittest.main()
