"""Disagreement-age quartiles and IQR, hand-calculated (sheet 4615).

Ages 7/8/9/10 days at as-of 2027-01-04. Inclusive type-7 quartiles:
Q1 position 1.75 -> 7.75, Q3 position 3.25 -> 9.25, IQR 1.50,
beside median/mean 8.5 on screen, print, all-batches print, and
both CSVs. Empty ages are undefined; one age has a real IQR of 0.
"""

import csv
import io
import unittest
from collections.abc import Mapping

from labelward.adjudication_aging import age_quartiles
from tests.http_helper import FieldValue, HttpDay
from tests.test_triage2897 import KNOWN_AT, triage_file


class AgingIqr4615Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "aging-iqr-batch",
                "format": "label_studio",
                "task_type": "classification",
                "label_set": "positive\nnegative\nneutral",
                "encoding": "utf-8",
                "text_field": "text",
                "image_field": "image",
                "label_from_name": "sentiment",
                "date_field": "",
                "annotator_map": "11=Lina\n12=Yara\n13=Mona\n14=Sara",
                "date_order": "unambiguous",
            },
            "batch_file",
            "aging-iqr.json",
            triage_file(),
        )
        self.assertEqual(status, 303, location)
        self.batch_id = self.store.list_batches()[0]["id"]
        items = {
            item["external_id"]: item for item in self.store.list_items(self.batch_id)
        }
        for ext, stamp in KNOWN_AT.items():
            self.store.db.execute(
                "UPDATE submissions SET submitted_at = ? WHERE item_id = ?",
                (stamp, items[ext]["id"]),
            )
        self.store.db.commit()
        self.items = items
        self.post(
            f"/item/{items['T6']['id']}/adjudicate",
            {
                "final_label": "positive",
                "reason": "Already decided.",
                "adjudicator": "QA lead",
            },
        )
        self.post(
            f"/item/{items['T7']['id']}/exclude",
            {"reason": "Duplicate.", "excluded_by": "QA lead"},
        )

    def tearDown(self) -> None:
        self.day.close()

    def post(self, path: str, fields: Mapping[str, FieldValue]) -> None:
        status, _, location = self.day.post_form(path, fields, referer=path)
        self.assertEqual(status, 303, location)
        self.assertNotIn("err=", location or "", location)

    def test_quartiles_helper_edges(self) -> None:
        self.assertIsNone(age_quartiles([]))
        self.assertEqual(age_quartiles([5]), (5.0, 5.0, 0.0))
        self.assertEqual(age_quartiles([10, 7, 9, 8]), (7.75, 9.25, 1.5))

    def test_age_iqr_screen_print_and_csv(self) -> None:
        report = self.store.adjudication_aging(self.batch_id, "2027-01-04")
        self.assertEqual([row["age_days"] for row in report["rows"]], [10, 9, 8, 7])
        self.assertEqual(report["age_q1_days"], 7.75)
        self.assertEqual(report["age_q3_days"], 9.25)
        self.assertEqual(report["age_iqr_days"], 1.5)

        no_as_of = self.store.adjudication_aging(self.batch_id)
        self.assertIsNone(no_as_of["age_q1_days"])
        self.assertIsNone(no_as_of["age_q3_days"])
        self.assertIsNone(no_as_of["age_iqr_days"])

        for path in (
            f"/batch/{self.batch_id}/adjudication-aging?as_of=2027-01-04",
            f"/batch/{self.batch_id}/adjudication-aging/print?as_of=2027-01-04",
            "/all-adjudication-aging/print?as_of=2027-01-04",
        ):
            status, page = self.day.get(path)
            self.assertEqual(status, 200, path)
            self.assertIn("first quartile age", page, path)
            self.assertIn("7.75", page, path)
            self.assertIn("third quartile age", page, path)
            self.assertIn("9.25", page, path)
            self.assertIn("interquartile range", page, path)
            self.assertIn("1.5", page, path)
            self.assertIn("Hyndman", page, path)

        for path in (
            f"/batch/{self.batch_id}/adjudication-aging.csv?as_of=2027-01-04",
            "/all-adjudication-aging.csv?as_of=2027-01-04",
        ):
            status, raw, _ = self.day.request("GET", path)
            self.assertEqual(status, 200, path)
            rows = list(csv.DictReader(io.StringIO(raw.decode())))
            self.assertEqual(len(rows), 4, path)
            self.assertTrue(all(row["age_q1_days"] == "7.75" for row in rows), path)
            self.assertTrue(all(row["age_q3_days"] == "9.25" for row in rows), path)
            self.assertTrue(all(row["age_iqr_days"] == "1.50" for row in rows), path)


if __name__ == "__main__":
    unittest.main()
