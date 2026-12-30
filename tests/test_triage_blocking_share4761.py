"""Blocking share beside the triage count.

Hand-calculated first (sheet 4761): the triage batch has 7 tasks
and 4 disagreements blocking delivery, so the blocking share is
4/7 = 57.14%. Adjudicating one leaves 3/7 = 42.86%. A batch with
no tasks has an undefined share, never 0; no target share is
invented.
"""

import csv
import io
import unittest
from decimal import Decimal

from tests.http_helper import HttpDay
from tests.test_triage2897 import triage_file


class TriageBlockingShareTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "triage-share-batch",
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
            "triage.json",
            triage_file(),
        )
        self.assertEqual(status, 303, location)
        self.assertNotIn("err=", location or "")
        self.batch_id = self.store.list_batches()[0]["id"]
        self.items = {
            item["external_id"]: item for item in self.store.list_items(self.batch_id)
        }
        for ext, path, fields in (
            (
                "T6",
                "adjudicate",
                {
                    "final_label": "positive",
                    "reason": "Already decided.",
                    "adjudicator": "QA lead",
                },
            ),
            (
                "T7",
                "exclude",
                {"reason": "Duplicate.", "excluded_by": "QA lead"},
            ),
        ):
            status, _, location = self.day.post_form(
                f"/item/{self.items[ext]['id']}/{path}",
                fields,
                referer=f"/item/{self.items[ext]['id']}",
            )
            self.assertEqual(status, 303, location)
            self.assertNotIn("err=", location or "")

    def tearDown(self) -> None:
        self.day.close()

    def test_share_screen_print_csv_and_after_adjudication(self) -> None:
        report = self.store.disagreement_triage(self.batch_id, "oldest")
        self.assertEqual(report["task_count"], 7)
        self.assertEqual(report["blocking_count"], 4)
        self.assertEqual(report["blocking_percent"], Decimal("57.14"))

        status, page = self.day.get(f"/batch/{self.batch_id}/triage?order=oldest")
        self.assertEqual(status, 200)
        self.assertIn("4 disagreement(s) blocking delivery", page)
        self.assertIn("of 7 task(s) (57.14%)", page)

        status, page = self.day.get(f"/batch/{self.batch_id}/triage/print?order=oldest")
        self.assertEqual(status, 200)
        self.assertIn("of 7 task(s) (57.14%)", page)

        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_id}/triage.csv?order=oldest"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual({row["task_count"] for row in rows}, {"7"})
        self.assertEqual({row["blocking_percent"] for row in rows}, {"57.14"})

        status, _, location = self.day.post_form(
            f"/item/{self.items['T4']['id']}/adjudicate",
            {
                "final_label": "negative",
                "reason": "Triage first.",
                "adjudicator": "QA lead",
            },
            referer=f"/item/{self.items['T4']['id']}",
        )
        self.assertEqual(status, 303, location)
        report = self.store.disagreement_triage(self.batch_id, "oldest")
        self.assertEqual(report["blocking_percent"], Decimal("42.86"))
        status, page = self.day.get(f"/batch/{self.batch_id}/triage?order=oldest")
        self.assertEqual(status, 200)
        self.assertIn("of 7 task(s) (42.86%)", page)

    def test_empty_batch_share_is_undefined(self) -> None:
        from typing import cast

        from labelward.store_quality_types import QualityReportRow
        from labelward.triage import triage_csv, triage_report

        empty = triage_report(cast(QualityReportRow, {"states": []}), "oldest")
        self.assertEqual(empty["task_count"], 0)
        self.assertIsNone(empty["blocking_percent"])
        self.assertIn("blocking_percent", triage_csv(empty))


if __name__ == "__main__":
    unittest.main()
