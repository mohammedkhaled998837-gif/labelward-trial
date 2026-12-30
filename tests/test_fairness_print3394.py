"""Printable assignment fairness sheet (sheet 3394).

Hand-calculated first: standing Sara 4, Omar 3, =Mona 2, Karl 1
= 10, shares 40/30/20/10%. Targets Sara=50, Omar=30, =Mona=20,
Nadia=0 (sum 100): expected 5/3/2/0, delta counts -1/0/0/0,
delta percentage points -10/0/0/0. Karl has assignments but no
target line; Nadia a target but no assignments; both stay visible.
One cancelled assignment is named beside the total, never load.
Print without entered targets refuses by name like the CSV.
"""

import csv
import io
import unittest
import urllib.parse

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

TARGETS = "Sara=50\nOmar=30\n=Mona=20\nNadia=0"


class FairnessPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.sara, _ = self.store.add_labeler("Sara")
        self.omar, _ = self.store.add_labeler("Omar")
        self.mona, _ = self.store.add_labeler("=Mona")
        self.karl, _ = self.store.add_labeler("Karl")
        self.store.add_labeler("Nadia")
        lines = ["id,text"] + [f"t-{i},message {i}" for i in range(11)]
        result = parse_csv("\n".join(lines) + "\n", ["positive", "negative"])
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "fairness-print-batch",
            "classification",
            ["positive", "negative"],
            "csv",
            result,
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        self.store.assign_batch(batch_id, [self.sara["id"]], 0)
        mine = self.store.assignments_for_labeler(self.sara["id"])
        self.assertEqual(len(mine), 11)
        for assignment in mine[4:7]:
            self.store.reassign_assignment(assignment["id"], self.omar["id"])
        for assignment in mine[7:9]:
            self.store.reassign_assignment(assignment["id"], self.mona["id"])
        self.store.reassign_assignment(mine[9]["id"], self.karl["id"])
        with self.store.db:
            self.store.db.execute(
                "UPDATE assignments SET status = 'cancelled' WHERE id = ?",
                (mine[10]["id"],),
            )

    def tearDown(self) -> None:
        self.day.close()

    def test_print_sheet_same_numbers_no_form(self) -> None:
        day, batch_id = self.day, self.batch_id
        query = urllib.parse.urlencode({"targets": TARGETS})
        status, screen = day.get(f"/batch/{batch_id}/assignment-fairness?{query}")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{batch_id}/assignment-fairness/print?{query}", screen)
        status, sheet = day.get(f"/batch/{batch_id}/assignment-fairness/print?{query}")
        self.assertEqual(status, 200)
        self.assertIn("Assignment fairness sheet", sheet)
        self.assertIn("Standing assignments:", sheet)
        self.assertIn("cancelled assignment(s) named", sheet)
        for needle in (
            "40.0000%",
            "30.0000%",
            "20.0000%",
            "10.0000%",
            "5.0000",
            "-1.0000",
            "-10.0000",
            "Karl",
            "Nadia",
            "Prepared by",
            "Reviewed by",
            "@media print",
        ):
            self.assertIn(needle, sheet)
        for banned in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(banned, sheet)
        status, csv_text = day.get(f"/batch/{batch_id}/assignment-fairness.csv?{query}")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(csv_text)))
        flat = [cell for row in rows for cell in row]
        self.assertIn("'=Mona", flat)

    def test_print_refusals_named(self) -> None:
        day, batch_id = self.day, self.batch_id
        status, body = day.get(f"/batch/{batch_id}/assignment-fairness/print")
        self.assertEqual(status, 400)
        self.assertIn("Refused", body)
        bad = urllib.parse.urlencode({"targets": "Sara=50"})
        status, body = day.get(f"/batch/{batch_id}/assignment-fairness/print?{bad}")
        self.assertEqual(status, 400)
        self.assertIn("Refused", body)
        query = urllib.parse.urlencode({"targets": TARGETS})
        status, _ = day.get(f"/batch/999999/assignment-fairness/print?{query}")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
