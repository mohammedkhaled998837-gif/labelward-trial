"""Printable delivery checklist sheet: same report, clean page.

Hand-calculated first: four declared items — two done, one missing
(=Client sign-off), one done then withdrawn — are standing 3, done 2,
missing 1, withdrawn 1, done share 66.67%, not ready to deliver with
the missing item named. The printed sheet carries exactly those
numbers, names the missing and withdrawn items, has no form, and an
empty checklist prints share undefined and not ready, never 0.
No checklist is imposed on paper either.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class ChecklistPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\nt-1,one\nt-2,two\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "checklist-print-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id

    def tearDown(self) -> None:
        self.day.close()

    def add(self, item: str, owner: str, due: str, state: str, **kw: str) -> int:
        return int(
            self.store.add_delivery_checklist_item(
                self.batch_id, item, owner, due, state, "QA lead", **kw
            )
        )

    def test_printable_checklist_sheet(self) -> None:
        store, day, batch_id = self.store, self.day, self.batch_id

        # Empty checklist: share undefined on paper, not ready.
        status, sheet = day.get(f"/batch/{batch_id}/delivery-checklist/print")
        self.assertEqual(status, 200)
        self.assertIn("undefined", sheet)
        self.assertIn("not ready to deliver", sheet)
        self.assertIn("No checklist items declared", sheet)
        self.assertNotIn("<form", sheet)

        self.add(
            "Final labels exported",
            "Sara",
            "2027-01-10",
            "done",
            done_date="2027-01-09",
            done_by="Sara",
        )
        self.add(
            "Quality report attached",
            "Omar",
            "2027-01-11",
            "done",
            done_date="2027-01-11",
            done_by="Omar <b>lead</b>",
        )
        self.add("=Client sign-off", "Mona", "2027-01-12", "missing")
        gone = self.add(
            "Old export removed",
            "Sara",
            "2027-01-08",
            "done",
            done_date="2027-01-08",
            done_by="Sara",
        )
        store.withdraw_delivery_checklist_item(batch_id, gone, "superseded", "QA lead")

        report = store.delivery_checklist(batch_id)
        self.assertEqual(
            (
                report["standing"],
                report["done"],
                report["missing"],
                report["withdrawn"],
            ),
            (3, 2, 1, 1),
        )
        self.assertEqual(str(report["percent_done"]), "66.67")
        self.assertFalse(report["ready"])

        # Screen links to the printable sheet beside the CSV.
        status, page = day.get(f"/batch/{batch_id}/delivery-checklist")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{batch_id}/delivery-checklist/print", page)

        status, sheet = day.get(f"/batch/{batch_id}/delivery-checklist/print")
        self.assertEqual(status, 200)
        for needle in (
            "Standing 3",
            "done 2",
            "missing 1",
            "withdrawn 1",
            "66.67%",
            "not ready to deliver",
            "=Client sign-off",
            "Old export removed",
            "Prepared by / date",
            "Reviewed by / date",
            "@media print",
        ):
            self.assertIn(needle, sheet)
        self.assertIn("Omar &lt;b&gt;lead&lt;/b&gt;", sheet)
        for banned in ("<form", "<input", "<button", "<select"):
            self.assertNotIn(banned, sheet)

        # CSV carries the same numbers, formula item escaped.
        status, body = day.get(f"/batch/{batch_id}/delivery-checklist.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(body)))
        self.assertEqual(len(rows), 4)
        by_item = {row["item"]: row for row in rows}
        self.assertIn("'=Client sign-off", by_item)
        first = rows[0]
        self.assertEqual(
            (first["standing"], first["done"], first["missing"]),
            ("3", "2", "1"),
        )
        self.assertEqual(first["percent_done"], "66.67")

        # Unknown batch is 404, like the screen.
        status, _ = day.get("/batch/999999/delivery-checklist/print")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
