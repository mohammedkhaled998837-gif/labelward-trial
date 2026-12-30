"""Printable all-batch rework-note edit decisions register and CSV.

Hand-calculated first: Alpha4038 Sara4038 t-1 sent back with note
"=fix <4038> tone", edited to "fix tone and spelling" by
"=Lead <4038>"; Omar4038 t-3 sent back "check spelling", edited
to "=check <4038> names" by Mona4038. Beta4038 Dana4038 t-1 sent
back "redo", edited to "redo carefully" with no actor recorded.
The register is Decisions 3, newest first not recorded, Mona4038,
Lead, batches Beta4038, Alpha4038, Alpha4038, each detail as
recorded. Empty is Decisions 0 named, CSV header only. Markup and
CSV formula cells escaped.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from labelward.store import Store
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]
LEAD = "=Lead <4038>"


def make_batch(store: Store, name: str) -> int:
    result = parse_csv("id,text\nt-1,one\nt-2,two\nt-3,three\nt-4,four\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    return int(batch_id)


class AllReworkNoteDecisionsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def sent_back(self, batch_id: int, labeler_id: int, note: str) -> int:
        assignment = next(
            a
            for a in self.store.assignments_for_labeler(labeler_id)
            if a["batch_id"] == batch_id and a["external_id"] == "t-1"
        )
        self.store.submit(
            assignment["id"], [{"label": "positive", "bbox": None, "coord": None}]
        )
        self.store.request_rework(assignment["id"], note, "Lead4038")
        return int(assignment["id"])

    def test_register_across_batches(self) -> None:
        status, sheet = self.day.get("/rework-note-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable rework-note decisions", sheet)
        self.assertIn("Decisions 0", sheet)
        self.assertIn("No rework note edit has been recorded", sheet)
        self.assertNotIn("<form", sheet)
        status, raw = self.day.get("/rework-note-decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)

        alpha = make_batch(self.store, "Alpha4038")
        beta = make_batch(self.store, "Beta4038")
        sara, _ = self.store.add_labeler("Sara4038")
        omar, _ = self.store.add_labeler("Omar4038")
        dana, _ = self.store.add_labeler("Dana4038")
        self.store.assign_batch(alpha, [sara["id"], omar["id"]], 1)
        self.store.assign_batch(beta, [dana["id"]], 0)
        sara_task = self.sent_back(alpha, sara["id"], "=fix <4038> tone")
        self.store.edit_rework_note(sara_task, "fix tone and spelling", LEAD)
        omar_task = self.sent_back(alpha, omar["id"], "check spelling")
        self.store.edit_rework_note(omar_task, "=check <4038> names", "Mona4038")
        dana_task = self.sent_back(beta, dana["id"], "redo")
        self.store.edit_rework_note(dana_task, "redo carefully")

        status, sheet = self.day.get("/rework-note-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 3", sheet)
        self.assertIn("Median rework-note decisions per batch: 1.50", sheet)
        for text in (
            "Alpha4038",
            "Beta4038",
            "fix tone and spelling",
            "=check &lt;4038&gt; names",
            "=Lead &lt;4038&gt;",
            "Mona4038",
            "not recorded",
        ):
            self.assertIn(text, sheet)
        self.assertNotIn("=Lead <4038>", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        order = [sheet.index(name) for name in ("Beta4038", "Mona4038", "Lead")]
        self.assertEqual(order, sorted(order))

        status, page = self.day.get(f"/batch/{alpha}")
        self.assertEqual(status, 200)
        self.assertIn("/rework-note-decisions/print", page)
        self.assertIn("/rework-note-decisions.csv", page)

        status, raw = self.day.get("/rework-note-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            [
                "batch",
                "detail",
                "by",
                "when",
                "median_rework_note_decisions_per_batch",
                "median_all_rework_note_decisions_per_actor",
            ],
        )
        self.assertEqual(len(rows), 4)
        self.assertEqual([row[4] for row in rows[1:]], ["1.50"] * 3)
        self.assertEqual([row[5] for row in rows[1:]], ["1.00"] * 3)
        self.assertEqual(
            [row[0] for row in rows[1:]],
            ["Beta4038", "Alpha4038", "Alpha4038"],
        )
        self.assertEqual(
            [row[2] for row in rows[1:]],
            ["not recorded", "Mona4038", "'=Lead <4038>"],
        )


if __name__ == "__main__":
    unittest.main()
