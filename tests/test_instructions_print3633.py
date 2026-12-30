"""Printable labeling instructions sheet.

Hand-calculated first: two sets, five versions. =Sentiment
(positive, negative): version 1 superseded after version 2
("sarcasm is negative", why: sarcasm cases) is put in force by
Lina. <Boxes> (cat, dog): version 1 in force, version 2 withdrawn
"draft not ready", version 3 upcoming "include tails" (why: tails
were cut). Totals: sets 2, versions 5, in force 2, upcoming 1,
superseded 1, withdrawn 1. The CSV carries the same five version
rows with the formula set name escaped as '=Sentiment.
"""

import csv
import io
import unittest

from tests.http_helper import HttpDay


class InstructionsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        store = self.day.store
        sentiment = store.create_instruction_set(
            "=Sentiment",
            ["positive", "negative"],
            "Label the overall tone.",
            "Sara",
        )
        v2 = store.add_instruction_version(
            sentiment["id"],
            "Label tone; sarcasm is negative.",
            "sarcasm cases",
            "Omar",
        )
        store.activate_instruction_version(v2["id"], "Lina", "2027-01-05")
        boxes = store.create_instruction_set(
            "<Boxes>", ["cat", "dog"], "Draw tight boxes.", "Sara"
        )
        draft = store.add_instruction_version(
            boxes["id"], "Draw loose boxes.", "faster", "Omar"
        )
        store.withdraw_instruction_version(draft["id"], "Sara", "draft not ready")
        store.add_instruction_version(
            boxes["id"], "Draw tight boxes; include tails.", "tails were cut", "Omar"
        )

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_sheet_same_instructions_as_screen_and_csv(self) -> None:
        day = self.day
        sets = self.day.store.list_instruction_sets()
        self.assertEqual(len(sets), 2)
        self.assertEqual(sum(len(s["versions"]) for s in sets), 5)
        status, page = day.get("/instructions")
        self.assertEqual(status, 200)
        self.assertIn("/instructions/print", page)
        self.assertIn("/instructions.csv", page)
        self.assertIn("Label tone; sarcasm is negative.", page)
        status, sheet = day.get("/instructions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable labeling instructions", sheet)
        self.assertIn("Instruction sets 2", sheet)
        self.assertIn("Versions 5", sheet)
        self.assertIn("In force 2", sheet)
        self.assertIn("Upcoming 1", sheet)
        self.assertIn("Superseded 1", sheet)
        self.assertIn("Withdrawn 1", sheet)
        self.assertIn("=Sentiment", sheet)
        self.assertIn("&lt;Boxes&gt;", sheet)
        self.assertNotIn("<Boxes>", sheet)
        self.assertIn("positive, negative", sheet)
        self.assertIn("Label the overall tone.", sheet)
        self.assertIn("Label tone; sarcasm is negative.", sheet)
        self.assertIn("Why this version: sarcasm cases", sheet)
        self.assertIn("Put in force by Lina on 2027-01-05", sheet)
        self.assertIn("Draw tight boxes; include tails.", sheet)
        self.assertIn("withdrawn: draft not ready", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by / date", sheet)
        self.assertIn("Reviewed by / date", sheet)
        status, raw = day.get("/instructions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            [
                "set",
                "labels",
                "version",
                "status",
                "text",
                "reason",
                "written_by",
                "detail",
                "median_versions_per_instruction_set",
            ],
        )
        self.assertEqual(len(rows), 6)
        by_key = {(row[0], row[2]): row for row in rows[1:]}
        self.assertEqual(
            by_key[("'=Sentiment", "1")][1:],
            [
                "positive, negative",
                "1",
                "superseded",
                "Label the overall tone.",
                "",
                "Sara",
                "",
                "2.50",
            ],
        )
        self.assertEqual(
            by_key[("'=Sentiment", "2")][3:],
            [
                "in-force",
                "Label tone; sarcasm is negative.",
                "sarcasm cases",
                "Omar",
                "put in force by Lina on 2027-01-05",
                "2.50",
            ],
        )
        self.assertEqual(
            by_key[("<Boxes>", "2")][3:],
            [
                "withdrawn",
                "Draw loose boxes.",
                "faster",
                "Omar",
                "withdrawn: draft not ready",
                "2.50",
            ],
        )
        self.assertEqual(by_key[("<Boxes>", "3")][3], "upcoming")

    def test_empty_instructions_sheet_named(self) -> None:
        day = HttpDay()
        try:
            status, sheet = day.get("/instructions/print")
            self.assertEqual(status, 200)
            self.assertIn("Instruction sets 0", sheet)
            self.assertIn("No instruction sets yet.", sheet)
            status, raw = day.get("/instructions.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(len(rows), 1)
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
