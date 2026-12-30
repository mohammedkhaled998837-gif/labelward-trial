"""Printable single-assignment sheet and CSV (blind, own answer only).

Hand-calculated first: batch "=Batch <b>3668</b>", task a-1 double
labeled, a-2 single. Sara answers a-1 positive, withdraws it (kept
in history), answers neutral, then corrects to positive: current
positive, original positive, history positive then neutral. Omar
answers a-1 negative. Lead sends Sara's assignment back for rework,
reason "check <tone>": status rework. Sara's sheet and CSV show
only her own answer and the send-back; Omar and any final never
appear, so the sheet stays blind like the assignment screen. The
CSV carries header + 1 row with the batch formula cell escaped.
The pending a-2 assignment names no answer yet. The sheet and CSV
read the same get_assignment as the assignment screen.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral"]


class AssignmentPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\na-1,=Task <i>one</i>\na-2,quiet task\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "=Batch <b>3668</b>", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        sara, _ = self.store.add_labeler("Sara")
        omar, _ = self.store.add_labeler("Omar")
        self.store.assign_batch(batch_id, [sara["id"], omar["id"]], 1)
        self.by_key = {}
        for labeler in self.store.list_labelers():
            for a in self.store.assignments_for_labeler(labeler["id"]):
                if a["batch_id"] == batch_id:
                    self.by_key[(a["external_id"], labeler["name"])] = a

    def tearDown(self) -> None:
        self.day.close()

    def answer(self, external_id: str, name: str, label: str) -> None:
        self.store.submit(
            self.by_key[(external_id, name)]["id"],
            [{"label": label, "bbox": None, "coord": None}],
        )

    def test_printable_assignment_blind_same_state_as_screen_and_csv(self) -> None:
        day, store = self.day, self.store
        sara_id = self.by_key[("a-1", "Sara")]["id"]
        self.answer("a-1", "Sara", "positive")
        store.withdraw_label(sara_id, "Sara")
        self.answer("a-1", "Sara", "neutral")
        self.answer("a-1", "Sara", "positive")
        self.answer("a-1", "Omar", "negative")
        store.request_rework(sara_id, "check <tone>", "Lead")

        status, page = day.get(f"/assignment/{sara_id}")
        self.assertEqual(status, 200)
        self.assertIn(f"/assignment/{sara_id}/print", page)
        self.assertIn(f"/assignment/{sara_id}.csv", page)

        status, sheet = day.get(f"/assignment/{sara_id}/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable assignment", sheet)
        for text in (
            "=Batch &lt;b&gt;3668&lt;/b&gt;",
            "a-1",
            "=Task &lt;i&gt;one&lt;/i&gt;",
            "Sara",
            "Status: rework",
            "current: positive; original: positive",
            "Sent back by Lead: check &lt;tone&gt;",
            "positive, negative, neutral",
        ):
            self.assertIn(text, sheet)
        # Blind: the other labeler and any final never appear.
        self.assertNotIn("Omar", sheet)
        self.assertNotIn("negative</strong>", sheet)
        self.assertNotIn("<b>3668</b>", sheet)
        self.assertNotIn("<i>one</i>", sheet)
        self.assertNotIn("check <tone>", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by / date", sheet)
        self.assertIn("Reviewed by / date", sheet)

        status, raw, _ = day.request("GET", f"/assignment/{sara_id}.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["batch"], "'=Batch <b>3668</b>")
        self.assertEqual(row["task"], "a-1")
        self.assertEqual(row["labeler"], "Sara")
        self.assertEqual(row["status"], "rework")
        self.assertEqual(row["current"], "positive")
        self.assertEqual(row["original"], "positive")
        self.assertIn("positive", row["history"])
        self.assertIn("neutral", row["history"])
        self.assertEqual(row["rework_requested_by"], "Lead")
        self.assertEqual(row["rework_reason"], "check <tone>")
        self.assertNotIn("Omar", raw.decode("utf-8"))

    def test_pending_assignment_and_unknown_assignment(self) -> None:
        day = self.day
        pending = [a for (ext, _name), a in self.by_key.items() if ext == "a-2"]
        self.assertEqual(len(pending), 1)
        assignment_id = pending[0]["id"]
        status, sheet = day.get(f"/assignment/{assignment_id}/print")
        self.assertEqual(status, 200)
        for text in (
            "Printable assignment",
            "a-2",
            "Status: pending",
            "no answer yet",
        ):
            self.assertIn(text, sheet)
        status, raw, _ = day.request("GET", f"/assignment/{assignment_id}.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["status"], "pending")
        self.assertEqual(rows[0]["current"], "")
        self.assertEqual(rows[0]["rework_reason"], "")

        status, _ = day.get("/assignment/999999/print")
        self.assertEqual(status, 404)
        status, _, _ = day.request("GET", "/assignment/999999.csv")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
