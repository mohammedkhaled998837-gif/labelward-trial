"""Printable batch-archive sheet.

Hand-calculated first: 5 tasks; Sara and Omar agree on 3 (final),
1 excluded, 1 unfinished, so tasks 5, final 3, excluded 1,
unfinished 1 and the batch is not archived. Excluding the last
unfinished task makes excluded 2, unfinished 0; archiving by the
QA lead then prints archived with who and why, counts 5/3/2/0.
An empty batch is named as having no tasks, never a finished one.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class ArchivePrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.sara, _ = self.store.add_labeler("Sara")
        self.omar, _ = self.store.add_labeler("Omar")
        lines = ["id,text"] + [f"t-{i},message {i}" for i in range(5)]
        result = parse_csv("\n".join(lines) + "\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "=closed <batch>", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        self.store.assign_batch(batch_id, [self.sara["id"], self.omar["id"]], 5)
        for labeler in (self.sara, self.omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                if assignment["external_id"] in ("t-0", "t-1", "t-2"):
                    self.store.submit(assignment["id"], [{"label": "positive"}])
        items = self.store.list_items(batch_id)
        self.store.exclude_item(items[3]["id"], "duplicate", "QA lead")

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_sheet_same_state_as_screen_and_csv(self) -> None:
        store, day, batch_id = self.store, self.day, self.batch_id
        state = store.batch_archive_state(batch_id)
        self.assertEqual(
            (
                state["tasks"],
                state["final"],
                state["excluded"],
                state["unfinished"],
                state["archived"],
            ),
            (5, 3, 1, 1, False),
        )
        status, page = day.get(f"/batch/{batch_id}/archive")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{batch_id}/archive/print", page)
        status, sheet = day.get(f"/batch/{batch_id}/archive/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable batch archive", sheet)
        self.assertIn("=closed &lt;batch&gt;", sheet)
        self.assertNotIn("<batch>", sheet)
        self.assertIn("Not archived", sheet)
        for needle in ("<td>5</td>", "<td>3</td>", "<td>1</td>"):
            self.assertIn(needle, sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by / date", sheet)
        self.assertIn("Reviewed by / date", sheet)
        # CSV carries the same counts, formula cell escaped.
        status, raw = day.get(f"/batch/{batch_id}/archive.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertEqual(
            (
                rows[0]["name"],
                rows[0]["tasks"],
                rows[0]["final"],
                rows[0]["excluded"],
                rows[0]["unfinished"],
                rows[0]["archived"],
            ),
            ("'=closed <batch>", "5", "3", "1", "1", "no"),
        )
        # Finish and archive: sheet names archived, who, and why.
        items = store.list_items(batch_id)
        store.exclude_item(items[4]["id"], "blank <scan>", "QA lead")
        store.archive_batch(batch_id, "QA <lead>", "delivered & closed")
        status, sheet = day.get(f"/batch/{batch_id}/archive/print")
        self.assertEqual(status, 200)
        self.assertIn("Archived", sheet)
        self.assertIn("QA &lt;lead&gt;", sheet)
        self.assertIn("delivered &amp; closed", sheet)
        self.assertIn("<td>2</td>", sheet)
        self.assertIn("<td>0</td>", sheet)
        self.assertNotIn("<form", sheet)

    def test_unfinished_only_and_unknown(self) -> None:
        result = parse_csv("id,text\nE1,one\n", LABELS)
        self.assertFalse(result["errors"])
        empty_id, _ = self.store.create_batch_from_import(
            "unfinished-archive", "classification", LABELS, "csv", result
        )
        assert isinstance(empty_id, int)
        status, sheet = self.day.get(f"/batch/{empty_id}/archive/print")
        self.assertEqual(status, 200)
        self.assertIn("Not archived", sheet)
        self.assertIn("<td>1</td>", sheet)
        self.assertNotIn("<form", sheet)
        status, _ = self.day.get("/batch/999999/archive/print")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
