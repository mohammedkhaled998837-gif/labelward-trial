"""Normalized entropy named as Pielou evenness (sheet 4654).

Hand-calculated first: the screen fixture finals are 5/3/2 of 10, so
H = 1.4855 bits over S = 3 labels present and Pielou evenness
J = H / log2(3) = 1.4855 / 1.5850 = 0.9372. That is the value the
screen already showed as normalized entropy; this sheet names it
(Pielou 1966) instead of adding a duplicate column. Equal finals
give a real J = 1; one label present and no finals stay undefined.
"""

import unittest
import urllib.parse
from pathlib import Path

from tests.http_helper import HttpDay
from tests.test_balance2918 import balance_file

ROOT = Path(__file__).resolve().parents[1]


class PielouNamingTest(unittest.TestCase):
    def test_readme_and_sources_name_pielou(self) -> None:
        for name in ("docs/balance-fairness.md", "docs/sources.md"):
            text = (ROOT / name).read_text(encoding="utf-8")
            self.assertIn("Pielou", text, name)
            self.assertIn("1966", text, name)


class PielouScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "pielou-batch",
                "format": "label_studio",
                "task_type": "classification",
                "label_set": "positive\nnegative\nneutral",
                "encoding": "utf-8",
                "text_field": "text",
                "image_field": "image",
                "label_from_name": "sentiment",
                "date_field": "",
                "annotator_map": "11=Lina\n12=Yara",
                "date_order": "unambiguous",
            },
            "batch_file",
            "balance.json",
            balance_file(),
        )
        self.assertEqual(status, 303, location)
        self.batch_id = self.day.store.list_batches()[0]["id"]

    def tearDown(self) -> None:
        self.day.close()

    def test_screen_and_print_name_pielou_with_hand_value(self) -> None:
        targets = "positive=40\nnegative=40\nneutral=20"
        query = urllib.parse.urlencode({"targets": targets})
        for path in (
            f"/batch/{self.batch_id}/balance?{query}",
            f"/batch/{self.batch_id}/balance/print?{query}",
        ):
            status, page = self.day.get(path)
            self.assertEqual(status, 200, path)
            self.assertIn("Pielou evenness 0.9372", page, path)
            self.assertIn("Pielou 1966", page, path)


if __name__ == "__main__":
    unittest.main()
