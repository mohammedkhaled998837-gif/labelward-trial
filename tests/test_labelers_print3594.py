"""Printable labelers roster.

Hand-calculated first: =Sara gets a 3-task batch and submits 1, so
3 assignments and 2 open, active. <Omar> gets a 2-task batch, submits
both, then is recorded as left: 2 assignments, 0 open, left named
with reason and recorder. Nadia has no work: 0 and 0, active.
Totals: labelers 3, active 2, left 1, assignments 5, open 2.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class LabelersPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.sara, _ = self.store.add_labeler("=Sara")
        self.omar, _ = self.store.add_labeler("<Omar>", joined_date="2026-01-01")
        self.nadia, _ = self.store.add_labeler("Nadia")
        for name, count, labeler, submitted in (
            ("sara batch", 3, self.sara, 1),
            ("omar batch", 2, self.omar, 2),
        ):
            lines = ["id,text"] + [
                f"{name}-{i},message {i}" for i in range(1, count + 1)
            ]
            result = parse_csv("\n".join(lines) + "\n", LABELS)
            self.assertFalse(result["errors"])
            batch_id, _ = self.store.create_batch_from_import(
                name, "classification", LABELS, "csv", result
            )
            assert isinstance(batch_id, int)
            self.store.assign_batch(batch_id, [labeler["id"]], 0)
            queue = self.store.assignments_for_labeler(labeler["id"])
            self.assertEqual(len(queue), count)
            for assignment in queue[:submitted]:
                self.store.submit(assignment["id"], [{"label": "positive"}])
        self.store.mark_labeler_left(
            self.omar["id"], "moved <away>", "QA lead", "2027-01-15"
        )

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_roster_same_rows_as_screen_and_csv(self) -> None:
        day = self.day
        status, page = day.get("/labelers")
        self.assertEqual(status, 200)
        self.assertIn("/labelers/print", page)
        self.assertIn("/labelers.csv", page)
        status, sheet = day.get("/labelers/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable labelers", sheet)
        self.assertIn("Labelers 3", sheet)
        self.assertIn("Active 2", sheet)
        self.assertIn("Left 1", sheet)
        self.assertIn("Assignments 5", sheet)
        self.assertIn("Open 2", sheet)
        self.assertIn("=Sara", sheet)
        self.assertIn("&lt;Omar&gt;", sheet)
        self.assertNotIn("<Omar>", sheet)
        self.assertIn("moved &lt;away&gt;", sheet)
        self.assertIn("QA lead", sheet)
        self.assertIn("Nadia", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by / date", sheet)
        self.assertIn("Reviewed by / date", sheet)
        status, raw, _ = day.request("GET", "/labelers.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))
        self.assertEqual(len(rows), 3)
        by_name = {r["labeler"]: r for r in rows}
        self.assertEqual(by_name["'=Sara"]["assignments"], "3")
        self.assertEqual(by_name["'=Sara"]["open"], "2")
        self.assertEqual(by_name["'=Sara"]["standing"], "active")
        self.assertEqual(by_name["<Omar>"]["assignments"], "2")
        self.assertEqual(by_name["<Omar>"]["open"], "0")
        self.assertIn("left", by_name["<Omar>"]["standing"])
        self.assertIn("moved <away>", by_name["<Omar>"]["standing"])
        self.assertEqual(by_name["Nadia"]["assignments"], "0")
        self.assertEqual(by_name["Nadia"]["open"], "0")

    def test_empty_roster_prints_named(self) -> None:
        day = HttpDay()
        try:
            status, sheet = day.get("/labelers/print")
            self.assertEqual(status, 200)
            self.assertIn("Labelers 0", sheet)
            self.assertIn("No labelers yet.", sheet)
            status, raw, _ = day.request("GET", "/labelers.csv")
            self.assertEqual(status, 200)
            self.assertEqual(len(raw.decode("utf-8").strip().splitlines()), 1)
        finally:
            day.close()
