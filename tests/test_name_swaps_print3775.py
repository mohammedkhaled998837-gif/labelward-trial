"""Printable labeler name-swaps register sheet and CSV.

Hand-calculated first: labelers "=Sara <3775>", Omar3775 and
Mona3775. Swap Sara with Omar by "=Lead <3775>", then swap the
second record (now carrying Sara's name) with Mona, no actor
recorded. The register carries name swaps 2, newest first (the
Mona swap first), recorded actors 1, the missing actor named not
recorded, and each detail says answers stay with their original
labeler records. Markup escaped on the sheet, CSV formula cells
escaped. The empty register names 0 and its CSV is header only.
Both read the same recorded labeler_names_swapped events.
"""

import csv
import io
import unittest

from tests.http_helper import HttpDay


class NameSwapsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        sara, _ = self.store.add_labeler("=Sara <3775>")
        omar, _ = self.store.add_labeler("Omar3775")
        mona, _ = self.store.add_labeler("Mona3775")
        self.store.swap_labeler_names(sara["id"], omar["id"], "=Lead <3775>")
        self.store.swap_labeler_names(omar["id"], mona["id"])

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_register_same_rows_as_events(self) -> None:
        day = self.day
        swaps = self.store.list_labeler_name_swaps()
        self.assertEqual(len(swaps), 2)
        self.assertIn("Mona3775", swaps[0]["detail"] or "")
        self.assertIn("Omar3775", swaps[1]["detail"] or "")

        status, page = day.get("/labelers")
        self.assertEqual(status, 200)
        self.assertIn("Correct swapped names", page)
        self.assertIn("/labelers/name-swaps/print", page)
        self.assertIn("/labelers/name-swaps.csv", page)

        status, sheet = day.get("/labelers/name-swaps/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable labeler name swaps", sheet)
        for text in (
            "Name swaps 2",
            "Recorded actors 1",
            "=Sara &lt;3775&gt;",
            "Omar3775",
            "Mona3775",
            "=Lead &lt;3775&gt;",
            "not recorded",
            "answers stay attached to their original labeler records",
        ):
            self.assertIn(text, sheet)
        self.assertLess(sheet.index("Mona3775"), sheet.index("Omar3775"))
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by / date", sheet)
        self.assertIn("Reviewed by / date", sheet)

        status, raw = day.get("/labelers/name-swaps.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            ["swap", "actor", "detail", "created_at", "median_name_swaps_per_actor"],
        )
        self.assertEqual(len(rows), 1 + 2)
        # One recorded actor with 1 swap; unrecorded outside: 1.00.
        self.assertEqual([r[4] for r in rows[1:]], ["1.00"] * 2)
        self.assertIn("Mona3775", rows[1][2])
        self.assertIn("Omar3775", rows[2][2])
        flat = [cell for row in rows for cell in row]
        self.assertIn("'=Lead <3775>", flat)

    def test_empty_register(self) -> None:
        day = HttpDay()
        try:
            status, sheet = day.get("/labelers/name-swaps/print")
            self.assertEqual(status, 200)
            self.assertIn("Name swaps 0", sheet)
            self.assertIn("No labeler names have been swapped", sheet)
            status, raw = day.get("/labelers/name-swaps.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(
                rows,
                [
                    [
                        "swap",
                        "actor",
                        "detail",
                        "created_at",
                        "median_name_swaps_per_actor",
                    ]
                ],
            )
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
