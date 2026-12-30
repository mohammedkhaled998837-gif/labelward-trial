"""Printable accepted singles register sheet and CSV for one batch.

Hand-calculated first: 4 tasks, overlap 0 between Sara and Omar;
t-1, t-2, t-3 submitted positive, t-4 left pending. Accept t-1
alone by "=Lead <3757>" with reason "=clear <3757>", then
accept-all by Mona accepts t-2 and t-3. The register carries
accepted singles 3 in task order (t-1, t-2, t-3), acceptors 2
(Lead 1, Mona 2), and t-4 is absent because nobody accepted it.
Markup escaped on the sheet, CSV formula cells escaped. The
companion batch has none: 0 named empty, CSV header only. Both
read the same quality single_labeled_tasks the delivery note
counts.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from labelward.store import Store
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def make_batch(store: Store, name: str) -> int:
    result = parse_csv("id,text\nt-1,one\nt-2,two\nt-3,three\nt-4,four\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    return int(batch_id)


class AcceptedSinglesPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.main = make_batch(self.store, "Singles main")
        self.companion = make_batch(self.store, "Singles companion")
        sara, _ = self.store.add_labeler("Sara")
        omar, _ = self.store.add_labeler("Omar")
        self.store.assign_batch(self.main, [sara["id"], omar["id"]], 0)
        for labeler in (sara, omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                if assignment["external_id"] in ("t-1", "t-2", "t-3"):
                    self.store.submit(assignment["id"], [{"label": "positive"}])
        items = {i["external_id"]: i for i in self.store.list_items(self.main)}
        self.store.accept_single(items["t-1"]["id"], "=Lead <3757>", "=clear <3757>")
        accepted = self.store.accept_all_singles(self.main, "Mona", "Tail accepted.")
        self.assertEqual(accepted, ["t-2", "t-3"])

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_register_same_rows_as_quality(self) -> None:
        day = self.day
        quality = self.store.quality(self.main)
        self.assertEqual(
            [t["external_id"] for t in quality["single_labeled_tasks"]],
            ["t-1", "t-2", "t-3"],
        )
        status, page = day.get(f"/batch/{self.main}")
        self.assertEqual(status, 200)
        self.assertIn("Single-labeled tasks", page)
        self.assertIn(f"/batch/{self.main}/accepted-singles/print", page)
        self.assertIn(f"/batch/{self.main}/accepted-singles.csv", page)

        status, sheet = day.get(f"/batch/{self.main}/accepted-singles/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable accepted singles", sheet)
        for text in (
            "Singles main",
            "Accepted singles 3",
            "Acceptors 2",
            "t-1",
            "t-2",
            "t-3",
            "positive",
            "=Lead &lt;3757&gt;",
            "=clear &lt;3757&gt;",
            "Mona",
            "Tail accepted.",
        ):
            self.assertIn(text, sheet)
        self.assertNotIn("t-4", sheet)
        self.assertLess(sheet.index("t-1"), sheet.index("t-2"))
        self.assertLess(sheet.index("t-2"), sheet.index("t-3"))
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by / date", sheet)
        self.assertIn("Reviewed by / date", sheet)

        status, raw = day.get(f"/batch/{self.main}/accepted-singles.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            [
                "task",
                "final",
                "labeled_by",
                "accepted_by",
                "why",
                "when",
                "median_accepted_singles_per_acceptor",
            ],
        )
        self.assertEqual(len(rows), 1 + 3)
        self.assertEqual([r[0] for r in rows[1:]], ["t-1", "t-2", "t-3"])
        self.assertEqual([r[6] for r in rows[1:]], ["1.50"] * 3)
        flat = [cell for row in rows for cell in row]
        self.assertIn("'=Lead <3757>", flat)
        self.assertIn("'=clear <3757>", flat)
        self.assertIn("Mona", flat)

    def test_empty_batch_and_unknown(self) -> None:
        day = self.day
        status, sheet = day.get(f"/batch/{self.companion}/accepted-singles/print")
        self.assertEqual(status, 200)
        self.assertIn("Accepted singles 0", sheet)
        self.assertIn("No single label has been accepted", sheet)
        status, raw = day.get(f"/batch/{self.companion}/accepted-singles.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows,
            [
                [
                    "task",
                    "final",
                    "labeled_by",
                    "accepted_by",
                    "why",
                    "when",
                    "median_accepted_singles_per_acceptor",
                ]
            ],
        )
        for path in (
            "/batch/999999/accepted-singles/print",
            "/batch/999999/accepted-singles.csv",
        ):
            status, _ = day.get(path)
            self.assertEqual(status, 404, path)


if __name__ == "__main__":
    unittest.main()
