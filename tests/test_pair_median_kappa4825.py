"""Median Cohen's kappa across the defined labeler pairs.

Hand-calculated first (sheet 4825): in the pair-matrix fixture
Amina-Bilal kappa is 0.0000 and Amina-Carmen kappa is 1.0000,
while the other four pairs never shared a finished task and stay
undefined, so the median of the defined kappas is the mean of the
two middle values, (0 + 1) / 2 = 0.5000, on screen, print and
every CSV row. Three defined kappas -0.5000, 0.2500 and 1.0000
sort to a median of 0.2500. No defined kappa at all is undefined,
never 0. No pass/fail band is applied.
"""

import csv
import io
import unittest
from typing import cast

from labelward.pair_matrix import pair_matrix_csv, pair_matrix_report
from labelward.store_quality_types import QualityReportRow
from tests.http_helper import HttpDay
from tests.test_pair_matrix2935 import pair_file


def quality(kappas: list[float | None]) -> QualityReportRow:
    names = [f"L{index}" for index in range(len(kappas) + 1)]
    return cast(
        QualityReportRow,
        {
            "per_labeler": [{"name": name} for name in names],
            "pairwise": [
                {
                    "labeler_a": names[index],
                    "labeler_b": names[index + 1],
                    "compared": 2,
                    "agreed": 1,
                    "disagreed": 1,
                    "raw_agreement": 0.5,
                    "kappa": kappa,
                    "scotts_pi": None,
                    "brennan_prediger": None,
                    "gwet_ac1": None,
                }
                for index, kappa in enumerate(kappas)
            ],
        },
    )


class PairMedianKappaTest(unittest.TestCase):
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

    def test_median_of_defined_kappas(self) -> None:
        report = self.store.pair_matrix(self.batch_id)
        self.assertEqual(report["median_kappa"], 0.5)
        self.assertEqual(
            pair_matrix_report(quality([1.0, -0.5, 0.25]))["median_kappa"],
            0.25,
        )
        self.assertIsNone(pair_matrix_report(quality([None, None]))["median_kappa"])
        rows = list(
            csv.DictReader(
                io.StringIO(pair_matrix_csv(pair_matrix_report(quality([None, None]))))
            )
        )
        self.assertEqual({row["median_kappa"] for row in rows}, {"undefined"})

    def test_screen_print_and_csv_carry_the_median(self) -> None:
        for path in (
            f"/batch/{self.batch_id}/pairs",
            f"/batch/{self.batch_id}/pairs/print",
        ):
            status, page = self.day.get(path)
            self.assertEqual(status, 200, path)
            self.assertIn("Median kappa", page)
            self.assertIn("0.5000", page)
        status, raw, _ = self.day.request("GET", f"/batch/{self.batch_id}/pairs.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual(len(rows), 6)
        self.assertEqual({row["median_kappa"] for row in rows}, {"0.5000"})


if __name__ == "__main__":
    unittest.main()
