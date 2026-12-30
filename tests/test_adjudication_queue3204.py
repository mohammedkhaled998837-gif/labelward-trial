"""Adjudication queue vs a leader-entered maximum wait, hand-calc first.

Fixture (same as triage/aging): blocking T1 known 2026-12-27,
T2 12-26, T3 12-28, T4 12-25. As-of 2027-01-04 ages T4=10, T2=9,
T1=8, T3=7. Maximum 8 days entered by the lead: within 2 (T1 at
the maximum, T3), over 2 (T4 by 2, T2 by 1), share within
2/4 = 50.00%. As-of 2026-12-26 with maximum 0: T4 age 1 over by 1,
T2 age 0 within, T1/T3 future-dated and out of the denominator,
share within 1/2 = 50.00%. No maximum: share undefined, never 0.
"""

import csv
import io
import unittest
from collections.abc import Mapping
from decimal import Decimal

from labelward.store_common import StoreError
from tests.http_helper import FieldValue, HttpDay
from tests.test_triage2897 import KNOWN_AT, triage_file


class AdjudicationQueueTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "queue-batch",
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
            "queue.json",
            triage_file(),
        )
        self.assertEqual(status, 303, location)
        self.batch_id = self.store.list_batches()[0]["id"]
        self.items = {
            item["external_id"]: item for item in self.store.list_items(self.batch_id)
        }
        for ext, stamp in KNOWN_AT.items():
            self.store.db.execute(
                "UPDATE submissions SET submitted_at = ? WHERE item_id = ?",
                (stamp, self.items[ext]["id"]),
            )
        self.store.db.commit()
        self.post(
            f"/item/{self.items['T6']['id']}/adjudicate",
            {
                "final_label": "positive",
                "reason": "Already decided.",
                "adjudicator": "QA lead",
            },
        )
        self.post(
            f"/item/{self.items['T7']['id']}/exclude",
            {"reason": "Duplicate.", "excluded_by": "QA lead"},
        )

    def tearDown(self) -> None:
        self.day.close()

    def post(self, path: str, fields: Mapping[str, FieldValue]) -> None:
        status, _, location = self.day.post_form(path, fields, referer=path)
        self.assertEqual(status, 303, location)
        self.assertNotIn("err=", location or "", location)

    def test_queue_against_entered_maximum(self) -> None:
        report = self.store.adjudication_aging(self.batch_id, "2027-01-04", "8")
        self.assertEqual(report["max_wait_days"], 8)
        self.assertEqual(report["within_count"], 2)
        self.assertEqual(report["over_count"], 2)
        self.assertEqual(report["percent_within"], Decimal("50.00"))
        verdicts = {
            row["external_id"]: (row["verdict"], row["days_over"])
            for row in report["rows"]
        }
        self.assertEqual(
            verdicts,
            {
                "T4": ("over maximum", 2),
                "T2": ("over maximum", 1),
                "T1": ("within maximum", 0),
                "T3": ("within maximum", 0),
            },
        )

        status, page = self.day.get(
            f"/batch/{self.batch_id}/adjudication-aging"
            "?as_of=2027-01-04&max_wait_days=8"
        )
        self.assertEqual(status, 200)
        self.assertIn("50.00%", page)
        self.assertIn("over maximum", page)
        self.assertIn("max_wait_days=8", page)

        status, raw, _ = self.day.request(
            "GET",
            f"/batch/{self.batch_id}/adjudication-aging.csv"
            "?as_of=2027-01-04&max_wait_days=8",
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual([row["external_id"] for row in rows], ["T4", "T2", "T1", "T3"])
        self.assertTrue(all(row["max_wait_days"] == "8" for row in rows))
        self.assertEqual(
            [row["verdict"] for row in rows],
            ["over maximum", "over maximum", "within maximum", "within maximum"],
        )
        self.assertEqual([row["days_over"] for row in rows], ["2", "1", "0", "0"])
        self.assertTrue(all(row["within_count"] == "2" for row in rows))
        self.assertTrue(all(row["over_count"] == "2" for row in rows))
        self.assertTrue(all(row["percent_within"] == "50.00" for row in rows))
        self.assertTrue(rows[0]["content"].startswith("'="))

    def test_future_dated_out_of_denominator_and_no_maximum(self) -> None:
        report = self.store.adjudication_aging(self.batch_id, "2026-12-26", "0")
        self.assertEqual(report["future_dated"], 2)
        self.assertEqual(report["within_count"], 1)
        self.assertEqual(report["over_count"], 1)
        self.assertEqual(report["percent_within"], Decimal("50.00"))
        verdicts = {row["external_id"]: row["verdict"] for row in report["rows"]}
        self.assertEqual(verdicts["T1"], "future-dated")
        self.assertEqual(verdicts["T3"], "future-dated")

        report = self.store.adjudication_aging(self.batch_id, "2027-01-04")
        self.assertIsNone(report["max_wait_days"])
        self.assertIsNone(report["percent_within"])
        self.assertEqual(report["within_count"], 0)
        self.assertEqual(report["over_count"], 0)
        self.assertTrue(
            all(row["verdict"] == "no maximum entered" for row in report["rows"])
        )

    def test_invalid_maximum_refused_by_name(self) -> None:
        for bad in ("-1", "1.5", "soon"):
            with self.assertRaises(StoreError) as caught:
                self.store.adjudication_aging(self.batch_id, "2027-01-04", bad)
            self.assertIn("maximum wait", str(caught.exception))
            status, page = self.day.get(
                f"/batch/{self.batch_id}/adjudication-aging"
                f"?as_of=2027-01-04&max_wait_days={bad}"
            )
            self.assertEqual(status, 200)
            self.assertIn("Refused", page)
            status, raw, _ = self.day.request(
                "GET",
                f"/batch/{self.batch_id}/adjudication-aging.csv"
                f"?as_of=2027-01-04&max_wait_days={bad}",
            )
            self.assertEqual(status, 400)
            self.assertIn("maximum wait", raw.decode())


if __name__ == "__main__":
    unittest.main()
