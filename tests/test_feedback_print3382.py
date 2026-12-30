"""Printable client feedback sheet: same report, clean page.

Hand-calculated first: five feedback items — blocking open, major
open, minor addressed, major addressed, minor withdrawn — are
standing 4, open 2, addressed 2, withdrawn 1, addressed share
50.00%, open by severity blocking 1, major 1, minor 0. The printed
sheet carries exactly those numbers, names the open references and
the withdrawn item, has no form, and an empty batch prints share
undefined, never 0. Severity is the leader's record; no response
deadline is invented on paper either.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class FeedbackPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\nt-1,one\nt-2,two\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "feedback-print-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id

    def tearDown(self) -> None:
        self.day.close()

    def add(self, reference: str, severity: str, state: str, **kw: str) -> int:
        return int(
            self.store.add_client_feedback(
                self.batch_id,
                reference,
                "2027-01-15",
                f"summary for {reference}",
                severity,
                state,
                "QA lead",
                **kw,
            )
        )

    def test_printable_feedback_sheet(self) -> None:
        store, day, batch_id = self.store, self.day, self.batch_id

        # Empty batch: share undefined on paper, never 0.
        status, sheet = day.get(f"/batch/{batch_id}/client-feedback/print")
        self.assertEqual(status, 200)
        self.assertIn("undefined", sheet)
        self.assertIn("No client feedback recorded", sheet)
        self.assertNotIn("<form", sheet)

        self.add("=CF-3382", "blocking", "open")
        self.add("CF-2", "major", "open")
        self.add(
            "CF-3",
            "minor",
            "addressed",
            addressed_date="2027-01-16",
            addressed_by="Yara",
            response="Fixed <b>now</b>",
        )
        self.add(
            "CF-4",
            "major",
            "addressed",
            addressed_date="2027-01-17",
            addressed_by="Lina",
            response="Explained",
        )
        gone = self.add("CF-5", "minor", "open")
        store.withdraw_client_feedback(batch_id, gone, "sent twice", "QA lead")

        report = store.client_feedback(batch_id)
        self.assertEqual(
            (
                report["standing"],
                report["open"],
                report["addressed"],
                report["withdrawn"],
            ),
            (4, 2, 2, 1),
        )
        self.assertEqual(str(report["percent_addressed"]), "50.00")

        # Screen links to the printable sheet beside the CSV.
        status, page = day.get(f"/batch/{batch_id}/client-feedback")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{batch_id}/client-feedback/print", page)

        status, sheet = day.get(f"/batch/{batch_id}/client-feedback/print")
        self.assertEqual(status, 200)
        for needle in (
            "Standing 4",
            "open 2",
            "addressed 2",
            "withdrawn 1",
            "50.00%",
            "blocking 1",
            "major 1",
            "minor 0",
            "=CF-3382",
            "CF-2",
            "CF-5",
            "withdrawn",
            "Prepared by / date",
            "Reviewed by / date",
            "@media print",
        ):
            self.assertIn(needle, sheet)
        self.assertIn("Fixed &lt;b&gt;now&lt;/b&gt;", sheet)
        for banned in ("<form", "<input", "<button", "<select"):
            self.assertNotIn(banned, sheet)

        # CSV carries the same numbers, formula reference escaped.
        status, body = day.get(f"/batch/{batch_id}/client-feedback.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(body)))
        self.assertEqual(len(rows), 5)
        self.assertEqual(rows[0]["reference"], "'=CF-3382")
        self.assertEqual(
            (rows[0]["standing"], rows[0]["open"], rows[0]["addressed"]),
            ("4", "2", "2"),
        )
        self.assertEqual(rows[0]["percent_addressed"], "50.00")

        # Unknown batch is 404, like the screen.
        status, _ = day.get("/batch/999999/client-feedback/print")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
