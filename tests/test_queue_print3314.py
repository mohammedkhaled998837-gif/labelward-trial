"""Printable adjudication queue sheet, hand-calc first.

Fixture (same as 3204): blocking T1 known 2026-12-27, T2 12-26,
T3 12-28, T4 12-25. As-of 2027-01-04 ages T4=10, T2=9, T1=8,
T3=7; oldest 10, median (8+9)/2 = 8.5, mean 34/4 = 8.5.
Maximum 8 entered by the lead: within 2, over 2 (T4 by 2, T2
by 1), share within 2/4 = 50.00%. No maximum: share undefined,
never 0. Print without an as-of refuses 400 like the CSV.
After adjudicating all four: blocking 0, ages undefined, share
undefined, no queue rows. Unknown batch 404.
"""

import unittest
from collections.abc import Mapping

from tests.http_helper import FieldValue, HttpDay
from tests.test_triage2897 import KNOWN_AT, triage_file


class QueuePrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "=queue-print",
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

    def test_printable_queue_sheet(self) -> None:
        base = f"/batch/{self.batch_id}/adjudication-aging"
        # Screen links to the print sheet with the entered values.
        status, page = self.day.get(base + "?as_of=2027-01-04&max_wait_days=8")
        self.assertEqual(status, 200)
        self.assertIn(base + "/print?as_of=2027-01-04", page)
        self.assertIn("max_wait_days=8", page)

        status, page = self.day.get(base + "/print?as_of=2027-01-04&max_wait_days=8")
        self.assertEqual(status, 200)
        self.assertIn("Printable adjudication queue", page)
        self.assertIn("=queue-print", page)
        self.assertIn("2027-01-04", page)
        self.assertIn("maximum wait 8 day(s)", page)
        self.assertIn("4 disagreement(s) blocking", page)
        self.assertIn("Oldest age\n        10 day(s)", page)
        self.assertIn("median age\n        8.5 day(s)", page)
        self.assertIn("mean age\n        8.5 day(s)", page)
        self.assertIn("2 within, 2 over", page)
        self.assertIn("50.00%", page)
        for ext in ("T4", "T2", "T1", "T3"):
            self.assertIn(ext, page)
        self.assertLess(page.index("T4"), page.index("T2"))
        self.assertLess(page.index("T2"), page.index("T1"))
        self.assertLess(page.index("T1"), page.index("T3"))
        self.assertIn("over maximum", page)
        self.assertIn("Prepared by", page)
        self.assertIn("Reviewed by", page)
        for tag in ("<form", "<input", "<button", "<select"):
            self.assertNotIn(tag, page)

        # No maximum: share undefined, never 0.
        status, page = self.day.get(base + "/print?as_of=2027-01-04")
        self.assertEqual(status, 200)
        self.assertIn("no maximum entered", page)
        self.assertIn("undefined", page)
        self.assertNotIn("0.00%", page)

        # No as-of: refused by name, like the CSV.
        status, raw, _ = self.day.request("GET", base + "/print")
        self.assertEqual(status, 400)
        self.assertIn("as-of", raw.decode())
        status, raw, _ = self.day.request("GET", base + "/print?as_of=not-a-date")
        self.assertEqual(status, 400)
        status, raw, _ = self.day.request(
            "GET", base + "/print?as_of=2027-01-04&max_wait_days=-1"
        )
        self.assertEqual(status, 400)

        # Unknown batch 404.
        status, _ = self.day.get(
            "/batch/999999/adjudication-aging/print?as_of=2027-01-04"
        )
        self.assertEqual(status, 404)

        # Adjudicate all four: empty queue prints undefined ages.
        for ext in ("T1", "T2", "T3", "T4"):
            self.post(
                f"/item/{self.items[ext]['id']}/adjudicate",
                {
                    "final_label": "positive",
                    "reason": "Decided in the queue review.",
                    "adjudicator": "QA lead",
                },
            )
        status, page = self.day.get(base + "/print?as_of=2027-01-04&max_wait_days=8")
        self.assertEqual(status, 200)
        self.assertIn("0 disagreement(s) blocking", page)
        self.assertIn("undefined", page)
        self.assertIn("No disagreement is blocking", page)


if __name__ == "__main__":
    unittest.main()
