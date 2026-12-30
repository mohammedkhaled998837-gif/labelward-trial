"""Printable labeler queue sheet.

Hand-calculated first: Sara3730 and Omar3730 double-label 3
tasks in batch "=Queue <3730>" (overlap 3), so Sara's queue
holds 3 assignments. Sara submits q-0 positive; Omar submits
all three negative. Sara's queue then reads assignments 3 =
submitted 1 + pending 2, open (pending + rework) 2, rework 0,
cancelled 0, in queue order pending q-1, q-2 before submitted
q-0 (rework first, then pending, then the rest, as the screen
orders it). The sheet is blind like the queue screen: Omar's
name and his answers never appear. Markup in the batch name is
escaped on the sheet and the CSV formula cell is escaped. A
labeler with nothing assigned names assignments 0 with a
header-only CSV; an unknown labeler is 404 on both routes.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral"]


class LabelerQueuePrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def test_empty_queue_named_and_unknown_404(self) -> None:
        idle, _ = self.store.add_labeler("Idle3730")
        status, sheet = self.day.get(f"/labeler/{idle['id']}/queue/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable labeler queue", sheet)
        self.assertIn("Assignments 0", sheet)
        self.assertIn("Nothing assigned yet", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        status, raw = self.day.get(f"/labeler/{idle['id']}/queue.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(list(csv.reader(io.StringIO(raw)))), 1)
        for path in ("/labeler/999999/queue/print", "/labeler/999999/queue.csv"):
            status, _ = self.day.get(path)
            self.assertEqual(status, 404, path)

    def test_queue_print_and_csv(self) -> None:
        sara, _ = self.store.add_labeler("=Sara <3730>")
        omar, _ = self.store.add_labeler("Omar3730")
        result = parse_csv(
            "id,text\nq-0,first task\nq-1,second task\nq-2,third task\n", LABELS
        )
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "=Queue <3730>", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.store.assign_batch(batch_id, [sara["id"], omar["id"]], 3)
        for assignment in self.store.assignments_for_labeler(sara["id"]):
            if assignment["external_id"] == "q-0":
                self.store.submit(assignment["id"], [{"label": "positive"}])
        for assignment in self.store.assignments_for_labeler(omar["id"]):
            self.store.submit(assignment["id"], [{"label": "negative"}])

        # Screen first: the queue lists her three tasks and links
        # the sheet and CSV.
        status, page = self.day.get(f"/labeler/{sara['id']}")
        self.assertEqual(status, 200)
        self.assertIn("q-1", page)
        self.assertIn(f"/labeler/{sara['id']}/queue/print", page)
        self.assertIn(f"/labeler/{sara['id']}/queue.csv", page)

        status, sheet = self.day.get(f"/labeler/{sara['id']}/queue/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable labeler queue", sheet)
        self.assertIn("=Sara &lt;3730&gt;", sheet)
        self.assertIn("Assignments 3", sheet)
        self.assertIn("Submitted 1", sheet)
        self.assertIn("Pending 2", sheet)
        self.assertIn("Open 2", sheet)
        self.assertIn("=Queue &lt;3730&gt;", sheet)
        # Queue order: pending q-1 and q-2 before submitted q-0.
        self.assertLess(sheet.index("q-1"), sheet.index("q-0"))
        self.assertLess(sheet.index("q-2"), sheet.index("q-0"))
        # Blind like the screen: no other labeler, no answers.
        self.assertNotIn("Omar3730", sheet)
        self.assertNotIn("negative", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)

        status, raw = self.day.get(f"/labeler/{sara['id']}/queue.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 4)
        self.assertEqual([r[2] for r in rows[1:]], ["q-1", "q-2", "q-0"])
        self.assertEqual([r[5] for r in rows[1:]], ["pending", "pending", "submitted"])
        self.assertIn("'=Queue <3730>", rows[1])
        self.assertNotIn("Omar3730", raw)


if __name__ == "__main__":
    unittest.main()
