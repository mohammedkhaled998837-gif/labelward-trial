"""Printable completion forecast sheet (sheet 3410).

Hand-calculated first: 12 tasks assigned to Sara, 5 reassigned to
=Mona, 1 Sara assignment cancelled (its item is unassigned, named
as not covered), Sara submits 2 and 1 goes to rework, =Mona
submits 1. Remaining Sara pending 3 + rework 1 = 4, =Mona pending
4, total 8, unassigned 1, open disagreements 0. Declared rates
Sara 2/day -> ceil(4/2) = 2 days, =Mona 1.5/day -> ceil(4/1.5) =
3 days. Start 2027-02-01: Sara finishes 2027-02-02, =Mona
2027-02-03, batch finish 2027-02-03 in 3 calendar days.
No start date or rate is invented: printing without them refuses
by name like the CSV.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay


class CapacityPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.sara, _ = self.store.add_labeler("Sara")
        self.mona, _ = self.store.add_labeler("=Mona")
        lines = ["id,text"] + [f"t-{i},message {i}" for i in range(12)]
        result = parse_csv("\n".join(lines) + "\n", ["positive", "negative"])
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "forecast-print-batch",
            "classification",
            ["positive", "negative"],
            "csv",
            result,
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        self.store.assign_batch(batch_id, [self.sara["id"]], 0)
        mine = self.store.assignments_for_labeler(self.sara["id"])
        self.assertEqual(len(mine), 12)
        for assignment in mine[7:12]:
            self.store.reassign_assignment(assignment["id"], self.mona["id"])
        with self.store.db:
            self.store.db.execute(
                "UPDATE assignments SET status = 'cancelled' WHERE id = ?",
                (mine[6]["id"],),
            )
            self.store.db.execute(
                "UPDATE assignments SET status = 'rework' WHERE id = ?",
                (mine[5]["id"],),
            )
        for assignment in mine[:2]:
            self.store.submit(assignment["id"], [{"label": "positive"}])
        mona_pending = [
            a
            for a in self.store.assignments_for_labeler(self.mona["id"])
            if a["status"] == "pending"
        ]
        self.store.submit(mona_pending[0]["id"], [{"label": "negative"}])
        self.query = (
            f"start=2027-02-01&rate_{self.sara['id']}=2&rate_{self.mona['id']}=1.5"
        )

    def tearDown(self) -> None:
        self.day.close()

    def test_print_sheet_same_numbers_no_form(self) -> None:
        day, batch_id = self.day, self.batch_id
        status, screen = day.get(f"/batch/{batch_id}/capacity?{self.query}")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{batch_id}/capacity/print?", screen)
        status, sheet = day.get(f"/batch/{batch_id}/capacity/print?{self.query}")
        self.assertEqual(status, 200)
        self.assertIn("Completion forecast sheet", sheet)
        for needle in (
            "Sara",
            "=Mona",
            "2027-02-01",
            "2027-02-02",
            "2027-02-03",
            "Total remaining assigned tasks: 8",
            "1 unassigned task(s)",
            "0 open disagreement(s)",
            "Not covered",
            "Prepared by",
            "Reviewed by",
            "@media print",
        ):
            self.assertIn(needle, sheet)
        for banned in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(banned, sheet)
        status, csv_text = day.get(f"/batch/{batch_id}/capacity.csv?{self.query}")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(csv_text)))
        self.assertIn(["Sara", "3", "1", "4", "2", "2", "2027-02-02"], rows)
        self.assertIn(["'=Mona", "4", "0", "4", "1.5", "3", "2027-02-03"], rows)
        self.assertIn(["Batch finish", "", "", "8", "", "3", "2027-02-03"], rows)

    def test_print_refusals_named(self) -> None:
        day, batch_id = self.day, self.batch_id
        status, body = day.get(f"/batch/{batch_id}/capacity/print")
        self.assertEqual(status, 400)
        self.assertIn("Refused", body)
        self.assertIn("start date", body)
        missing = f"start=2027-02-01&rate_{self.sara['id']}=2"
        status, body = day.get(f"/batch/{batch_id}/capacity/print?{missing}")
        self.assertEqual(status, 400)
        self.assertIn("=Mona", body)
        zero = f"start=2027-02-01&rate_{self.sara['id']}=0&rate_{self.mona['id']}=1.5"
        status, body = day.get(f"/batch/{batch_id}/capacity/print?{zero}")
        self.assertEqual(status, 400)
        self.assertIn("Sara", body)
        status, _ = day.get(f"/batch/999999/capacity/print?{self.query}")
        self.assertEqual(status, 404)

    def test_archived_finished_batch_prints_named_no_finish(self) -> None:
        result = parse_csv("id,text\nd-1,done message\n", ["positive", "negative"])
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "forecast-done-batch",
            "classification",
            ["positive", "negative"],
            "csv",
            result,
        )
        assert isinstance(batch_id, int)
        self.store.assign_batch(batch_id, [self.sara["id"]], 0)
        pending = [
            a
            for a in self.store.assignments_for_labeler(self.sara["id"])
            if a["batch_id"] == batch_id and a["status"] == "pending"
        ]
        self.assertEqual(len(pending), 1)
        self.store.submit(pending[0]["id"], [{"label": "positive"}])
        for item in self.store.list_items(batch_id):
            self.store.exclude_item(item["id"], "client withdrew", "QA lead")
        self.store.archive_batch(batch_id, "QA lead", "finished and filed")
        status, sheet = self.day.get(
            f"/batch/{batch_id}/capacity/print?start=2027-02-01"
        )
        self.assertEqual(status, 200)
        self.assertIn("archived", sheet)
        self.assertIn("Total remaining assigned tasks: 0", sheet)
        self.assertIn("no finish date", sheet)
        self.assertNotIn("<form", sheet)


if __name__ == "__main__":
    unittest.main()
