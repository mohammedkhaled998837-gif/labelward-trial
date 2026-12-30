"""Printable labeler merge register.

Hand-calculated first: labelers "=Keep <3720>", "=Dup <3720>",
"Third3720"; merge Dup into Keep by "=Lead <3720>", merge
Third into Keep with no actor, then undo the second merge:
merges 2 = standing 1 + undone 1, newest first, so the median
standing merges per kept labeler is 1.00 on the sheet and every
CSV row. Markup escaped on the sheet, CSV formula cells escaped,
no actor named "not recorded" on the sheet. An empty register
names merges 0, its median is undefined, and its CSV is the
header only.
"""

import csv
import io
import unittest

from tests.http_helper import HttpDay


class LabelerMergesPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def test_empty_register_named(self) -> None:
        status, sheet = self.day.get("/labelers/merges/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable labeler merges", sheet)
        self.assertIn("Merges 0", sheet)
        self.assertIn(
            "Median standing labeler merges per kept labeler: undefined",
            sheet,
        )
        self.assertIn("No labeler merges yet", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        status, raw = self.day.get("/labelers/merges.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows,
            [
                [
                    "merge",
                    "merged_id",
                    "merged_name_current",
                    "keep_id",
                    "keep_name_current",
                    "standing",
                    "merged_by",
                    "created_at",
                    "undone_at",
                    "median_standing_labeler_merges_per_kept_labeler",
                ]
            ],
        )

    def test_merges_print_and_csv(self) -> None:
        keep, _ = self.store.add_labeler("=Keep <3720>")
        dup, _ = self.store.add_labeler("=Dup <3720>")
        third, _ = self.store.add_labeler("Third3720")
        first = self.store.merge_labelers(keep["id"], dup["id"], "=Lead <3720>")
        second = self.store.merge_labelers(keep["id"], third["id"])
        self.assertTrue(self.store.undo_merge_labelers(second, "Lead3720"))

        # Screen first: the Labelers register matches the hand
        # calc (merges 2, second undone) and links the sheet/CSV.
        status, page = self.day.get("/labelers")
        self.assertEqual(status, 200)
        self.assertIn(f"Merge #{first}", page)
        self.assertIn(f"Merge #{second}", page)
        self.assertIn("(undone)", page)
        self.assertIn("/labelers/merges/print", page)
        self.assertIn("/labelers/merges.csv", page)

        status, sheet = self.day.get("/labelers/merges/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable labeler merges", sheet)
        self.assertIn("Merges 2", sheet)
        self.assertIn("Standing 1", sheet)
        self.assertIn("Undone 1", sheet)
        self.assertIn("Median standing labeler merges per kept labeler: 1.00", sheet)
        self.assertIn("=Keep &lt;3720&gt;", sheet)
        self.assertIn("=Dup &lt;3720&gt;", sheet)
        self.assertIn("Third3720", sheet)
        self.assertIn("=Lead &lt;3720&gt;", sheet)
        self.assertIn("not recorded", sheet)
        self.assertIn("undone", sheet)
        # Newest first, as on screen.
        self.assertLess(
            sheet.index(f"<td>#{second}</td>"), sheet.index(f"<td>#{first}</td>")
        )
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)

        status, raw = self.day.get("/labelers/merges.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(
            rows[0],
            [
                "merge",
                "merged_id",
                "merged_name_current",
                "keep_id",
                "keep_name_current",
                "standing",
                "merged_by",
                "created_at",
                "undone_at",
                "median_standing_labeler_merges_per_kept_labeler",
            ],
        )
        self.assertEqual([r[9] for r in rows[1:]], ["1.00", "1.00"])
        self.assertEqual([r[0] for r in rows[1:]], [str(second), str(first)])
        self.assertIn("'=Keep <3720>", rows[1])
        self.assertIn("'=Dup <3720>", rows[2])
        self.assertIn("'=Lead <3720>", rows[2])
        self.assertIn("undone", rows[1])
        self.assertIn("standing", rows[2])


if __name__ == "__main__":
    unittest.main()
