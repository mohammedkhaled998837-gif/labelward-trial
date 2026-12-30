"""Unanimous-task share beside Fleiss' kappa (sheet 4444).

Worked example first. Fixed panel A/B/C rates four tasks
pos,pos,pos / pos,pos,neg / neg,neg,neg / pos,neg,neg. Two of
the four included tasks are unanimous (every answer the same
label), so the unanimous share is 2/4 = 0.5000 beside observed
agreement 2/3. No included task: count 0, share undefined,
never an invented 0 share. Tasks where nobody pair agrees are
a real 0 share.
"""

import csv
import io
import unittest

from labelward.fleiss import fleiss_csv, fleiss_report
from tests.http_helper import HttpDay
from tests.test_conger4325 import LABELS, PANEL
from tests.test_fleiss3006 import TASKS, fleiss_file


class UnanimousUnitTest(unittest.TestCase):
    def test_worked_example_and_csv(self) -> None:
        report = fleiss_report(LABELS, PANEL, 2, 0)
        self.assertEqual(report["unanimous_tasks"], 2)
        self.assertAlmostEqual(report["unanimous_share"] or 0, 0.5)
        rows = list(csv.DictReader(io.StringIO(fleiss_csv(report))))
        summary = {r["measure"]: r["value"] for r in rows if r["kind"] == "summary"}
        self.assertEqual(summary["unanimous_tasks"], "2")
        self.assertEqual(summary["unanimous_share"], "0.5000")

    def test_empty_undefined_and_real_zero(self) -> None:
        empty = fleiss_report(LABELS, [], 0, 0)
        self.assertEqual(empty["unanimous_tasks"], 0)
        self.assertIsNone(empty["unanimous_share"])
        split = fleiss_report(
            LABELS,
            [["positive", "negative", "rare"], ["positive", "negative", "rare"]],
            0,
            0,
        )
        self.assertEqual(split["unanimous_tasks"], 0)
        self.assertEqual(split["unanimous_share"], 0.0)


class UnanimousScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "unanimous-batch",
                "format": "label_studio",
                "task_type": "classification",
                "label_set": "positive\nnegative\nrare",
                "encoding": "utf-8",
                "text_field": "text",
                "image_field": "image",
                "label_from_name": "sentiment",
                "date_field": "",
                "annotator_map": "11=Amina\n12=Bilal\n13=Carmen",
                "date_order": "unambiguous",
            },
            "batch_file",
            "unanimous.json",
            fleiss_file(TASKS),
        )
        self.assertEqual(status, 303, location)
        self.batch_id = self.day.store.list_batches()[0]["id"]

    def tearDown(self) -> None:
        self.day.close()

    def test_screen_print_csv_agree_with_worked_example(self) -> None:
        for path in (
            f"/batch/{self.batch_id}/fleiss",
            f"/batch/{self.batch_id}/fleiss/print",
        ):
            status, page = self.day.get(path)
            self.assertEqual(status, 200, path)
            for text in ("Unanimous", "0.5000"):
                self.assertIn(text, page, path)
        status, raw, _ = self.day.request("GET", f"/batch/{self.batch_id}/fleiss.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        summary = {r["measure"]: r["value"] for r in rows if r["kind"] == "summary"}
        self.assertEqual(summary["unanimous_tasks"], "2")
        self.assertEqual(summary["unanimous_share"], "0.5000")
