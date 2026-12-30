"""Median raw agreement across compared labeler pairs.

Hand-calculated first (sheet 4819): Amina-Bilal agree 2/4 = 0.5000
and Amina-Carmen agree 2/2 = 1.0000; every other pair compared 0
and stays out, so the median of 0.5000 and 1.0000 is their mean
0.7500. No compared pair at all means undefined, never zero.
"""

import csv
import io
import unittest

from tests.http_helper import HttpDay
from tests.test_pair_matrix2935 import pair_file


class PairMedianAgreementTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "pair-median-batch",
                "format": "label_studio",
                "task_type": "classification",
                "label_set": "positive\nnegative",
                "encoding": "utf-8",
                "text_field": "text",
                "image_field": "image",
                "label_from_name": "sentiment",
                "date_field": "",
                "annotator_map": "11=Amina\n12=Bilal\n13=Carmen\n14=Dalia",
                "date_order": "unambiguous",
            },
            "batch_file",
            "pairs.json",
            pair_file(),
        )
        self.assertEqual(status, 303, location)
        self.assertNotIn("err=", location or "")
        self.batch_id = self.store.list_batches()[0]["id"]

    def tearDown(self) -> None:
        self.day.close()

    def test_median_screen_print_csv(self) -> None:
        report = self.store.pair_matrix(self.batch_id)
        self.assertEqual(report["median_raw_agreement"], 0.75)
        status, page = self.day.get(f"/batch/{self.batch_id}/pairs")
        self.assertEqual(status, 200)
        self.assertIn("Median raw agreement", page)
        self.assertIn("0.7500", page)
        status, page = self.day.get(f"/batch/{self.batch_id}/pairs/print")
        self.assertEqual(status, 200)
        self.assertIn("Median raw agreement", page)
        self.assertIn("0.7500", page)
        status, raw, _ = self.day.request("GET", f"/batch/{self.batch_id}/pairs.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual(len(rows), 6)
        for row in rows:
            self.assertEqual(row["median_raw_agreement"], "0.7500")


if __name__ == "__main__":
    unittest.main()
