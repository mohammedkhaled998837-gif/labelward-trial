"""Printable batch instructions citation.

Hand-calculated first: batch "=Tone batch <3732>" (2 tasks) cites
instruction set "=Tone <3732>" version 1, text
"=Label the <tone> as written.", written by "=Lead <3732>".
Attached before assigning Sara and Omar, so assignments cite
version 1 too: Attached 1, Cited versions 1, sheet rows 2
(attached + assignment citation), CSV header + 2 rows, markup
escaped on the sheet and formula cells escaped in the CSV.
A batch with nothing attached names Attached 0, Cited versions 0
and "No instructions recorded for this batch", CSV header + 1
none row. Unknown batch 404 on both routes.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral"]


class BatchInstructionsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def _batch(self, name: str) -> int:
        result = parse_csv("id,text\nt-0,first\nt-1,second\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        return batch_id

    def test_none_recorded_named_and_unknown_404(self) -> None:
        batch_id = self._batch("plain3732")
        status, sheet = self.day.get(f"/batch/{batch_id}/instructions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable batch instructions", sheet)
        self.assertIn("Attached 0", sheet)
        self.assertIn("Cited versions 0", sheet)
        self.assertIn("No instructions recorded for this batch", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        status, raw = self.day.get(f"/batch/{batch_id}/instructions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1][1], "none recorded")
        for path in (
            "/batch/999999/instructions/print",
            "/batch/999999/instructions.csv",
        ):
            status, _ = self.day.get(path)
            self.assertEqual(status, 404)

    def test_attached_citation_print_and_csv(self) -> None:
        sara, _ = self.store.add_labeler("Sara3732")
        omar, _ = self.store.add_labeler("Omar3732")
        iset = self.store.create_instruction_set(
            "=Tone <3732>",
            LABELS,
            "=Label the <tone> as written.",
            "=Lead <3732>",
        )
        batch_id = self._batch("=Tone batch <3732>")
        self.store.attach_instructions(
            batch_id, iset["versions"][0]["id"], "=Lead <3732>"
        )
        self.store.assign_batch(batch_id, [sara["id"], omar["id"]], 2)
        status, screen = self.day.get(f"/batch/{batch_id}")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{batch_id}/instructions/print", screen)
        self.assertIn(f"/batch/{batch_id}/instructions.csv", screen)
        status, sheet = self.day.get(f"/batch/{batch_id}/instructions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable batch instructions", sheet)
        self.assertIn("Attached 1", sheet)
        self.assertIn("Cited versions 1", sheet)
        self.assertIn("=Tone &lt;3732&gt; version 1", sheet)
        self.assertIn("=Label the &lt;tone&gt; as written.", sheet)
        self.assertNotIn("<tone>", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        status, raw = self.day.get(f"/batch/{batch_id}/instructions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(
            [row[1] for row in rows[1:]], ["attached", "assignment citation"]
        )
        self.assertEqual(rows[1][2], "'=Tone <3732>")
        self.assertEqual(rows[1][5], "'=Label the <tone> as written.")
