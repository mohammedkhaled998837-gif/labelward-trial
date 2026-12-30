"""Disagreement aging, hand-calculated first (sheet 3042).

Same fixture as triage: blocking T1 known 2026-12-27, T2 12-26,
T3 12-28, T4 12-25; T5 agreed, T6 adjudicated, T7 excluded out.
As-of 2027-01-04 ages: T4=10, T2=9, T1=8, T3=7 days, oldest
first T4,T2,T1,T3; oldest age 10, median 8.5, mean 8.5.
No as-of: screen asks, nothing aged, CSV refuses. As-of
2026-12-26: T1 and T3 are future-dated and named as such.
"""

import csv
import io
import re
import unittest
from collections.abc import Mapping

from tests.http_helper import FieldValue, HttpDay
from tests.test_triage2897 import KNOWN_AT, triage_file


class AdjudicationAgingTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "aging-batch",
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
            "aging.json",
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

    def screen_order(self, page: str) -> list[str]:
        return [
            ext
            for _rank, ext in re.findall(
                r'<td>(\d+)</td><td><a href="/item/\d+">(T\d)</a>', page
            )
        ]

    def test_aging_oldest_first_at_entered_as_of(self) -> None:
        day, batch_id = self.day, self.batch_id
        _, disagreements = day.get(f"/batch/{batch_id}/disagreements")
        self.assertIn(f"/batch/{batch_id}/adjudication-aging", disagreements)

        status, page = day.get(f"/batch/{batch_id}/adjudication-aging")
        self.assertEqual(status, 200)
        self.assertIn("4 disagreement(s) blocking delivery", page)
        self.assertIn("no default", page)
        self.assertEqual(self.screen_order(page), [])

        status, raw, _ = day.request("GET", f"/batch/{batch_id}/adjudication-aging.csv")
        self.assertEqual(status, 400)
        self.assertIn("as-of", raw.decode().lower())

        status, page = day.get(f"/batch/{batch_id}/adjudication-aging?as_of=2027-13-40")
        self.assertEqual(status, 200)
        self.assertIn("Refused", page)
        self.assertEqual(self.screen_order(page), [])

        report = self.store.adjudication_aging(batch_id, "2027-01-04")
        self.assertEqual(report["blocking_count"], 4)
        self.assertEqual(
            [row["external_id"] for row in report["rows"]],
            ["T4", "T2", "T1", "T3"],
        )
        self.assertEqual([row["age_days"] for row in report["rows"]], [10, 9, 8, 7])
        self.assertEqual(report["oldest_age_days"], 10)
        self.assertEqual(report["median_age_days"], 8.5)
        self.assertEqual(report["mean_age_days"], 8.5)
        self.assertEqual(report["future_dated"], 0)

        status, page = day.get(f"/batch/{batch_id}/adjudication-aging?as_of=2027-01-04")
        self.assertEqual(status, 200)
        self.assertEqual(self.screen_order(page), ["T4", "T2", "T1", "T3"])
        self.assertIn("2027-01-04", page)
        self.assertIn(
            f"/batch/{batch_id}/adjudication-aging.csv?as_of=2027-01-04",
            page,
        )

        status, raw, _ = day.request(
            "GET",
            f"/batch/{batch_id}/adjudication-aging.csv?as_of=2027-01-04",
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual([row["external_id"] for row in rows], ["T4", "T2", "T1", "T3"])
        self.assertEqual([row["age_days"] for row in rows], ["10", "9", "8", "7"])
        self.assertTrue(all(row["as_of"] == "2027-01-04" for row in rows))
        # T4 content is a formula-shaped text; escaped in CSV.
        self.assertTrue(rows[0]["content"].startswith("'="))

    def test_future_dated_named_and_adjudicating_removes(self) -> None:
        report = self.store.adjudication_aging(self.batch_id, "2026-12-26")
        self.assertEqual(report["future_dated"], 2)
        ages = {row["external_id"]: row["age_days"] for row in report["rows"]}
        self.assertEqual(ages, {"T4": 1, "T2": 0, "T1": -1, "T3": -2})

        self.post(
            f"/item/{self.items['T4']['id']}/adjudicate",
            {
                "final_label": "negative",
                "reason": "Oldest first.",
                "adjudicator": "QA lead",
            },
        )
        report = self.store.adjudication_aging(self.batch_id, "2027-01-04")
        self.assertEqual(report["blocking_count"], 3)
        self.assertEqual(report["rows"][0]["external_id"], "T2")
        self.assertEqual(report["oldest_age_days"], 9)


if __name__ == "__main__":
    unittest.main()
