"""Printable labeler merge decisions register and CSV.

Hand-calculated first: Sara3995 merged into Omar3995 by
"=Lead <3995>", that merge undone by Mona3995, then Lina3995 merged
into Karim3995 by Dana3995. The register is Decisions 3 = merged 2
+ undone 1, newest first Dana/Mona/Lead, each row naming the detail
as recorded and who decided. Empty is Decisions 0 named, CSV header
only. Markup is escaped and CSV formula cells are escaped.
"""

import csv
import io
import unittest

from tests.http_helper import HttpDay


class LabelerMergeDecisionsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def test_register(self) -> None:
        status, sheet = self.day.get("/labelers/merge-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable labeler merge decisions", sheet)
        self.assertIn("Decisions 0", sheet)
        self.assertIn("No labeler merge decision has been recorded", sheet)
        self.assertNotIn("<form", sheet)
        status, raw = self.day.get("/labelers/merge-decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)

        ids = {}
        for name in ("Sara3995", "Omar3995", "Lina3995", "Karim3995"):
            row, _ = self.store.add_labeler(name)
            ids[name] = row["id"]
        merge_id = self.store.merge_labelers(
            ids["Omar3995"], ids["Sara3995"], "=Lead <3995>"
        )
        self.assertTrue(self.store.undo_merge_labelers(merge_id, "Mona3995"))
        self.store.merge_labelers(ids["Karim3995"], ids["Lina3995"], "Dana3995")

        status, sheet = self.day.get("/labelers/merge-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 3", sheet)
        self.assertIn("Merged 2", sheet)
        self.assertIn("Undone 1", sheet)
        self.assertIn("Sara3995", sheet)
        self.assertIn("Omar3995", sheet)
        self.assertIn("=Lead &lt;3995&gt;", sheet)
        self.assertNotIn("=Lead <3995>", sheet)
        self.assertNotIn("<form", sheet)
        self.assertNotIn("<input", sheet)
        self.assertNotIn("<button", sheet)
        order = [sheet.index(name) for name in ("Dana3995", "Mona3995", "Lead")]
        self.assertEqual(order, sorted(order))

        status, page = self.day.get("/labelers")
        self.assertEqual(status, 200)
        self.assertIn("/labelers/merge-decisions/print", page)
        self.assertIn("/labelers/merge-decisions.csv", page)

        status, raw = self.day.get("/labelers/merge-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            [
                "action",
                "detail",
                "by",
                "when",
                "median_labeler_merge_decisions_per_actor",
            ],
        )
        self.assertEqual(len(rows), 4)
        self.assertEqual([row[4] for row in rows[1:]], ["1.00"] * 3)
        self.assertEqual([row[0] for row in rows[1:]], ["merged", "undone", "merged"])
        self.assertEqual(
            [row[2] for row in rows[1:]],
            ["Dana3995", "Mona3995", "'=Lead <3995>"],
        )
        self.assertIn("Sara3995", rows[3][1])
        self.assertIn("Omar3995", rows[3][1])


if __name__ == "__main__":
    unittest.main()
