"""Median per-task agreement beside Fleiss observed agreement.

Hand-calculated first: three included tasks with three raters
each carry per-task agreement P_i of 1 (pos pos pos), 1/3
(pos pos neg) and 1/3 (pos neg neg), so the median task
agreement is 1/3 = 0.3333 while the observed agreement, the mean
of the same values, is 5/9 = 0.5556. Four tasks with P_i of 1,
1/2, 1/3 and 1/2 give the even median (1/2 + 1/2) / 2 = 0.5000.
No included task means the median is undefined, never 0.
"""

import csv
import io
import unittest

from labelward.fleiss import fleiss_csv, fleiss_report
from tests.http_helper import HttpDay
from tests.test_fleiss3006 import fleiss_file


class FleissMedianTaskTest(unittest.TestCase):
    def test_median_task_agreement_hand_examples(self) -> None:
        report = fleiss_report(
            ["positive", "negative"],
            [
                ["positive", "positive", "positive"],
                ["positive", "positive", "negative"],
                ["positive", "negative", "negative"],
            ],
            0,
            0,
        )
        self.assertAlmostEqual(report["median_task_agreement"] or 0, 1 / 3)
        self.assertAlmostEqual(report["observed"] or 0, 5 / 9)
        rows = {
            r["measure"]: r["value"]
            for r in csv.DictReader(io.StringIO(fleiss_csv(report)))
            if r["kind"] == "summary"
        }
        self.assertEqual(rows["median_task_agreement"], "0.3333")
        self.assertEqual(rows["observed_agreement"], "0.5556")

        even = fleiss_report(
            ["positive", "negative"],
            [
                ["positive"] * 4,
                ["positive"] * 3 + ["negative"],
                ["positive"] * 2 + ["negative"] * 2,
                ["positive"] + ["negative"] * 3,
            ],
            0,
            0,
        )
        self.assertAlmostEqual(even["median_task_agreement"] or 0, 0.5)

        empty = fleiss_report(["positive", "negative"], [], 2, 0)
        self.assertIsNone(empty["median_task_agreement"])
        rows = {
            r["measure"]: r["value"]
            for r in csv.DictReader(io.StringIO(fleiss_csv(empty)))
            if r["kind"] == "summary"
        }
        self.assertEqual(rows["median_task_agreement"], "undefined")

    def test_screen_print_and_csv_show_median(self) -> None:
        day = HttpDay()
        try:
            tasks = [
                ("T1", [(11, "positive"), (12, "positive"), (13, "positive")]),
                ("T2", [(11, "positive"), (12, "positive"), (13, "negative")]),
                ("T3", [(11, "positive"), (12, "negative"), (13, "negative")]),
            ]
            status, _, location = day.post_multipart(
                "/import",
                {
                    "batch_name": "fleiss-median",
                    "format": "label_studio",
                    "task_type": "classification",
                    "label_set": "positive\nnegative",
                    "encoding": "utf-8",
                    "text_field": "text",
                    "image_field": "image",
                    "label_from_name": "sentiment",
                    "date_field": "",
                    "annotator_map": "11=Amina\n12=Bilal\n13=Carmen",
                    "date_order": "unambiguous",
                },
                "batch_file",
                "fleiss.json",
                fleiss_file(tasks),
            )
            self.assertEqual(status, 303, location)
            batch_id = day.store.list_batches()[0]["id"]
            report = day.store.fleiss_kappa(batch_id)
            self.assertAlmostEqual(report["median_task_agreement"] or 0, 1 / 3)
            status, page = day.get(f"/batch/{batch_id}/fleiss")
            self.assertEqual(status, 200)
            self.assertIn("Median task agreement", page)
            self.assertIn("0.3333", page)
            status, printed = day.get(f"/batch/{batch_id}/fleiss/print")
            self.assertEqual(status, 200)
            self.assertIn("Median task agreement", printed)
            self.assertIn("0.3333", printed)
            status, raw = day.get(f"/batch/{batch_id}/fleiss.csv")
            self.assertEqual(status, 200)
            rows = {
                r["measure"]: r["value"]
                for r in csv.DictReader(io.StringIO(raw))
                if r["kind"] == "summary"
            }
            self.assertEqual(rows["median_task_agreement"], "0.3333")
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
