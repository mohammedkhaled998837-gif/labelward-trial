"""Disagreement-age range, hand-calculated (sheet 4690).

Ages 10/9/8/7 at as-of 2027-01-04: oldest 10 minus youngest 7
gives an age range of 3 days beside IQR 1.50 and MAD 1.00 on
screen, print, all-batches print, and both CSVs. Empty is
undefined; one age has a real range of 0; future-dated signed
ages stay in the same population.
"""

import csv
import io
import unittest
from collections.abc import Mapping

from labelward.adjudication_aging import age_range
from tests.http_helper import FieldValue, HttpDay
from tests.test_triage2897 import KNOWN_AT, triage_file


class AgingRange4690Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "aging-range-batch",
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
            "aging-range.json",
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

    def test_range_helper_edges(self) -> None:
        self.assertIsNone(age_range([]))
        self.assertEqual(age_range([5]), 0)
        self.assertEqual(age_range([10, 7, 9, 8]), 3)
        self.assertEqual(age_range([-2, 0, 4, 10, 20]), 22)

    def test_age_range_screen_print_and_csv(self) -> None:
        report = self.store.adjudication_aging(self.batch_id, "2027-01-04")
        self.assertEqual([row["age_days"] for row in report["rows"]], [10, 9, 8, 7])
        self.assertEqual(report["age_range_days"], 3)
        self.assertEqual(report["age_iqr_days"], 1.5)
        self.assertEqual(report["age_mad_days"], 1.0)
        no_as_of = self.store.adjudication_aging(self.batch_id)
        self.assertIsNone(no_as_of["age_range_days"])
        for path in (
            f"/batch/{self.batch_id}/adjudication-aging?as_of=2027-01-04",
            f"/batch/{self.batch_id}/adjudication-aging/print?as_of=2027-01-04",
            "/all-adjudication-aging/print?as_of=2027-01-04",
        ):
            status, page = self.day.get(path)
            self.assertEqual(status, 200, path)
            flat = " ".join(page.split())
            self.assertRegex(flat, r"age range 3(\.00)? day\(s\)", path)
        for path in (
            f"/batch/{self.batch_id}/adjudication-aging.csv?as_of=2027-01-04",
            "/all-adjudication-aging.csv?as_of=2027-01-04",
        ):
            status, raw, _ = self.day.request("GET", path)
            self.assertEqual(status, 200, path)
            rows = list(csv.DictReader(io.StringIO(raw.decode())))
            self.assertEqual(len(rows), 4, path)
            self.assertTrue(all(row["age_range_days"] == "3" for row in rows), path)


if __name__ == "__main__":
    unittest.main()
