"""Light's kappa beside Fleiss, Randolph and Conger (sheet 4355).

Hand-calculated first. Label set positive/negative/rare, rare never
used. Fixed panel A/B/C rates four tasks pos,pos,pos /
pos,pos,neg / neg,neg,neg / pos,neg,neg. Light (1971) averages
Cohen's kappa over the labeler pairs: AB agree 3/4, chance
3/4*1/2 + 1/4*1/2 = 1/2, kappa 1/2; AC agree 2/4, chance
3/4*1/4 + 1/4*3/4 = 3/8, kappa (1/2 - 3/8) / (5/8) = 1/5; BC
agree 3/4, chance 1/2*1/4 + 1/2*3/4 = 1/2, kappa 1/2. Mean over
the 3 pairs = (1/2 + 1/5 + 1/2) / 3 = 2/5 = 0.4000, beside
Fleiss 0.3333 and Conger 0.3846. A varying panel, no included
task, or a pair whose chance agreement is 1 (its Cohen kappa
undefined) makes Light's kappa undefined, never 0 or 1 and never
a mean over the remaining pairs.
"""

import csv
import io
import unittest

from labelward.fleiss import fleiss_csv, fleiss_report
from tests.http_helper import HttpDay
from tests.test_conger4325 import LABELS, PANEL
from tests.test_fleiss3006 import TASKS, fleiss_file


class LightUnitTest(unittest.TestCase):
    def test_hand_example_and_csv(self) -> None:
        report = fleiss_report(LABELS, PANEL, 2, 0)
        self.assertEqual(report["light_pairs"], 3)
        self.assertAlmostEqual(report["light_kappa"] or 0, 2 / 5)
        self.assertAlmostEqual(report["kappa"] or 0, 1 / 3)
        self.assertAlmostEqual(report["conger_kappa"] or 0, 5 / 13)
        rows = list(csv.DictReader(io.StringIO(fleiss_csv(report))))
        summary = {r["measure"]: r["value"] for r in rows if r["kind"] == "summary"}
        self.assertEqual(summary["light_pairs"], "3")
        self.assertEqual(summary["light_kappa"], "0.4000")

    def test_undefined_cases(self) -> None:
        varying = fleiss_report(
            LABELS,
            [PANEL[0], {"A": "positive", "B": "positive", "D": "negative"}],
            0,
            0,
        )
        self.assertIsNone(varying["light_pairs"])
        self.assertIsNone(varying["light_kappa"])
        empty = fleiss_report(LABELS, [], 0, 0)
        self.assertIsNone(empty["light_pairs"])
        self.assertIsNone(empty["light_kappa"])
        # A and B always positive: their pair chance agreement is 1,
        # so that Cohen kappa is undefined and no mean is invented.
        stuck_pair = fleiss_report(
            LABELS,
            [
                {"A": "positive", "B": "positive", "C": "positive"},
                {"A": "positive", "B": "positive", "C": "negative"},
            ],
            0,
            0,
        )
        self.assertEqual(stuck_pair["light_pairs"], 3)
        self.assertIsNone(stuck_pair["light_kappa"])
        anonymous = fleiss_report(LABELS, [["positive"] * 3], 0, 0)
        self.assertIsNone(anonymous["light_kappa"])


class LightScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "light-batch",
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
            "light.json",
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
            for text in ("Light", "1971", "0.4000"):
                self.assertIn(text, page, path)
        status, raw, _ = self.day.request("GET", f"/batch/{self.batch_id}/fleiss.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        summary = {r["measure"]: r["value"] for r in rows if r["kind"] == "summary"}
        self.assertEqual(summary["light_pairs"], "3")
        self.assertEqual(summary["light_kappa"], "0.4000")
