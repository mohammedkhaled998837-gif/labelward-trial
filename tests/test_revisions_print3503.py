"""Printable answer revisions sheet (sheet 3503).

Hand-calculated first. Labels positive/negative/neutral, labelers
<Mona> and =Karim, tasks =X1, <X2>, X3, X4, overlap 3 of 4:
- =X1: Mona positive, Karim negative, adjudicated positive
  -> 3 events.
- <X2>: Mona positive then changes to negative, Karim negative
  -> Mona has 2 versions (original positive, current negative),
  3 events, the one revised task.
- X3: both neutral -> 2 events.
- X4: one positive answer, accepted single -> 2 events.
Totals: 4 tasks, 8 answer versions (2+3+2+1), 1 revised task,
1 adjudicated, 1 accepted single, 0 final corrections,
0 excluded, 10 events. CSV header + 10 rows, formula cells
(=X1, =Karim) escaped; markup (<Mona>, <X2>) escaped on the sheet.
The printable sheet reads the same store report as the screen and
CSV and carries no form.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral"]


def answer(label: str) -> list[dict[str, object]]:
    return [{"label": label, "bbox": None, "coord": None}]


class RevisionsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        mona, _ = self.store.add_labeler("<Mona>")
        karim, _ = self.store.add_labeler("=Karim")
        lines = ["id,text", "=X1,one", "<X2>,two", "X3,three", "X4,four"]
        result = parse_csv("\n".join(lines) + "\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "revisions-print-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        self.store.assign_batch(batch_id, [mona["id"], karim["id"]], 3)
        by_key = {}
        for labeler in (mona, karim):
            for a in self.store.assignments_for_labeler(labeler["id"]):
                by_key[(a["external_id"], labeler["name"])] = a
        submit = self.store.submit
        submit(by_key[("=X1", "<Mona>")]["id"], answer("positive"))
        submit(by_key[("=X1", "=Karim")]["id"], answer("negative"))
        submit(by_key[("<X2>", "<Mona>")]["id"], answer("positive"))
        submit(by_key[("<X2>", "=Karim")]["id"], answer("negative"))
        submit(by_key[("<X2>", "<Mona>")]["id"], answer("negative"))
        submit(by_key[("X3", "<Mona>")]["id"], answer("neutral"))
        submit(by_key[("X3", "=Karim")]["id"], answer("neutral"))
        x4 = [(name, a) for (ext, name), a in by_key.items() if ext == "X4"]
        self.assertEqual(len(x4), 1)
        submit(x4[0][1]["id"], answer("positive"))
        items = {i["external_id"]: i for i in self.store.list_items(batch_id)}
        self.store.adjudicate(
            items["=X1"]["id"], answer("positive"), "Lead decision.", "QA lead"
        )
        self.store.accept_single(items["X4"]["id"], "QA lead", "Only labeler.")

    def tearDown(self) -> None:
        self.day.close()

    def test_print_sheet_matches_hand_calc(self) -> None:
        batch_id = self.batch_id
        status, page = self.day.get(f"/batch/{batch_id}/revisions")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{batch_id}/revisions/print", page)

        status, sheet = self.day.get(f"/batch/{batch_id}/revisions/print")
        self.assertEqual(status, 200)
        for text in (
            "Printable answer revisions",
            "revisions-print-batch",
            "4 task(s)",
            "8 answer version(s)",
            "1 revised task(s)",
            "1 adjudicated",
            "1 accepted single(s)",
            "0 final correction(s)",
            "0 excluded",
            "10 event(s)",
            "=X1",
            "&lt;X2&gt;",
            "&lt;Mona&gt;",
            "=Karim",
            "original",
            "current",
            "adjudication",
            "accepted_single",
            "final positive (adjudicated)",
            "Prepared by",
            "Reviewed by",
            "@media print",
        ):
            self.assertIn(text, sheet)
        self.assertNotIn("<Mona>", sheet)
        self.assertNotIn("<X2>", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)

        status, raw, _ = self.day.request("GET", f"/batch/{batch_id}/revisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual(len(rows), 10)
        self.assertTrue(any(r["external_id"] == "'=X1" for r in rows))
        self.assertTrue(any(r["actor"] == "'=Karim" for r in rows))

    def test_unknown_and_archived(self) -> None:
        status, _, _ = self.day.request("GET", "/batch/999999/revisions/print")
        self.assertEqual(status, 404)
        self.store.archive_batch(self.batch_id, "QA lead", "finished and filed")
        status, sheet = self.day.get(f"/batch/{self.batch_id}/revisions/print")
        self.assertEqual(status, 200)
        self.assertIn("archived", sheet)
        self.assertIn("10 event(s)", sheet)


if __name__ == "__main__":
    unittest.main()
