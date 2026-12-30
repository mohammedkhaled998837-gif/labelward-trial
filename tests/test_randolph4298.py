"""Randolph free-marginal kappa beside Fleiss (sheet 4298).

Hand-calculated first. Label set positive/negative/rare, rare never
used, so q = 3 categories. Tasks pos pos pos / pos pos neg /
neg neg neg / pos neg neg give P_i = 1, 1/3, 1, 1/3 and observed
agreement 2/3 = 0.6667. Assignments positive 6, negative 6, rare 0
of 12: Fleiss expected 0.5 and kappa 0.3333. Randolph (2005)
expected agreement is 1/q = 1/3, so kappa-free is
(2/3 - 1/3) / (2/3) = 0.5000. No included task, or fewer than two
categories, is undefined, never 0. Every answer the same label with
q = 3 gives kappa-free 1.0000 as a true value while Fleiss stays
undefined.
"""

import csv
import io
import unittest

from labelward.fleiss import fleiss_csv, fleiss_report
from tests.http_helper import HttpDay
from tests.test_fleiss3006 import TASKS, fleiss_file

LABELS = ["positive", "negative", "rare"]
ANSWERS = [
    ["positive", "positive", "positive"],
    ["positive", "positive", "negative"],
    ["negative", "negative", "negative"],
    ["positive", "negative", "negative"],
]


class RandolphUnitTest(unittest.TestCase):
    def test_hand_example_and_csv(self) -> None:
        report = fleiss_report(LABELS, ANSWERS, 2, 0)
        self.assertEqual(report["categories"], 3)
        self.assertAlmostEqual(report["observed"] or 0, 2 / 3)
        self.assertAlmostEqual(report["kappa"] or 0, 1 / 3)
        self.assertAlmostEqual(report["randolph_kappa"] or 0, 0.5)
        rows = list(csv.DictReader(io.StringIO(fleiss_csv(report))))
        summary = {r["measure"]: r["value"] for r in rows if r["kind"] == "summary"}
        self.assertEqual(summary["categories"], "3")
        self.assertEqual(summary["fleiss_kappa"], "0.3333")
        self.assertEqual(summary["randolph_free_marginal_kappa"], "0.5000")

    def test_undefined_and_all_same(self) -> None:
        empty = fleiss_report(LABELS, [], 0, 0)
        self.assertIsNone(empty["randolph_kappa"])
        one_category = fleiss_report(["positive"], [["positive"] * 3], 0, 0)
        self.assertEqual(one_category["categories"], 1)
        self.assertIsNone(one_category["randolph_kappa"])
        all_same = fleiss_report(LABELS, [["positive"] * 3] * 2, 0, 0)
        self.assertIsNone(all_same["kappa"])
        self.assertEqual(all_same["randolph_kappa"], 1.0)


class RandolphScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "randolph-batch",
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
            "randolph.json",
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
            for text in ("Randolph", "2005", "0.5000", "0.3333"):
                self.assertIn(text, page, path)
        status, raw, _ = self.day.request("GET", f"/batch/{self.batch_id}/fleiss.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        summary = {r["measure"]: r["value"] for r in rows if r["kind"] == "summary"}
        self.assertEqual(summary["categories"], "3")
        self.assertEqual(summary["randolph_free_marginal_kappa"], "0.5000")
