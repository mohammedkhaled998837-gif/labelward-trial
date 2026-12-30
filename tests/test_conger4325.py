"""Conger's kappa beside Fleiss and Randolph (sheet 4325).

Hand-calculated first. Label set positive/negative/rare, rare never
used. Fixed panel A/B/C rates four tasks pos,pos,pos /
pos,pos,neg / neg,neg,neg / pos,neg,neg, so observed agreement is
2/3 = 0.6667. Each labeler's own positive share: A 3/4, B 1/2,
C 1/4, negatives complementary. Conger (1980) chance agreement per
labeler pair: AB 3/4*1/2 + 1/4*1/2 = 1/2, AC 3/4*1/4 + 1/4*3/4 =
3/8, BC 1/2*1/4 + 1/2*3/4 = 1/2; mean expected 11/24 = 0.4583.
Conger kappa = (2/3 - 11/24) / (1 - 11/24) = 5/13 = 0.3846,
beside Fleiss 0.3333 (pooled marginals) and Randolph 0.5000
(q = 3). A varying panel, no included task, or every answer the
same label is undefined, never 0 or 1.
"""

import csv
import io
import unittest

from labelward.fleiss import fleiss_csv, fleiss_report
from tests.http_helper import HttpDay
from tests.test_fleiss3006 import TASKS, fleiss_file

LABELS = ["positive", "negative", "rare"]
PANEL = [
    {"A": "positive", "B": "positive", "C": "positive"},
    {"A": "positive", "B": "positive", "C": "negative"},
    {"A": "negative", "B": "negative", "C": "negative"},
    {"A": "positive", "B": "negative", "C": "negative"},
]


class CongerUnitTest(unittest.TestCase):
    def test_hand_example_and_csv(self) -> None:
        report = fleiss_report(LABELS, PANEL, 2, 0)
        self.assertEqual(report["conger_panel_labelers"], 3)
        self.assertAlmostEqual(report["conger_expected"] or 0, 11 / 24)
        self.assertAlmostEqual(report["conger_kappa"] or 0, 5 / 13)
        self.assertAlmostEqual(report["kappa"] or 0, 1 / 3)
        self.assertAlmostEqual(report["randolph_kappa"] or 0, 0.5)
        rows = list(csv.DictReader(io.StringIO(fleiss_csv(report))))
        summary = {r["measure"]: r["value"] for r in rows if r["kind"] == "summary"}
        self.assertEqual(summary["conger_panel_labelers"], "3")
        self.assertEqual(summary["conger_expected_agreement"], "0.4583")
        self.assertEqual(summary["conger_kappa"], "0.3846")

    def test_undefined_cases(self) -> None:
        varying = fleiss_report(
            LABELS,
            [PANEL[0], {"A": "positive", "B": "positive", "D": "negative"}],
            0,
            0,
        )
        self.assertIsNone(varying["conger_panel_labelers"])
        self.assertIsNone(varying["conger_expected"])
        self.assertIsNone(varying["conger_kappa"])
        empty = fleiss_report(LABELS, [], 0, 0)
        self.assertIsNone(empty["conger_kappa"])
        all_same = fleiss_report(
            LABELS,
            [{"A": "positive", "B": "positive", "C": "positive"}] * 2,
            0,
            0,
        )
        self.assertEqual(all_same["conger_panel_labelers"], 3)
        self.assertEqual(all_same["conger_expected"], 1.0)
        self.assertIsNone(all_same["conger_kappa"])
        anonymous = fleiss_report(LABELS, [["positive"] * 3], 0, 0)
        self.assertIsNone(anonymous["conger_kappa"])


class CongerScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "conger-batch",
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
            "conger.json",
            fleiss_file(TASKS),
        )
        self.assertEqual(status, 303, location)
        self.batch_id = self.day.store.list_batches()[0]["id"]

    def tearDown(self) -> None:
        self.day.close()

    def test_screen_print_csv_agree_with_hand(self) -> None:
        for path in (
            f"/batch/{self.batch_id}/fleiss",
            f"/batch/{self.batch_id}/fleiss/print",
        ):
            status, page = self.day.get(path)
            self.assertEqual(status, 200, path)
            for text in ("Conger", "1980", "0.3846", "0.4583"):
                self.assertIn(text, page, path)
        status, raw, _ = self.day.request("GET", f"/batch/{self.batch_id}/fleiss.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        summary = {r["measure"]: r["value"] for r in rows if r["kind"] == "summary"}
        self.assertEqual(summary["conger_panel_labelers"], "3")
        self.assertEqual(summary["conger_expected_agreement"], "0.4583")
        self.assertEqual(summary["conger_kappa"], "0.3846")
