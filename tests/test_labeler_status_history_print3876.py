"""Printable labeler departures and reactivations register + CSV.

Hand-calculated first: labelers Sara3876, Omar3876, Mona3876.
Sara is recorded as left (reason "=moved <3876> away", recorded
by "=Lead <3876>"), Omar as left (reason "contract ended", by
Mona3876), then Sara is reactivated (reason "returned", by
Omar3876). Reactivating clears the leaving fields on Sara's
row, so the register is the paper trace: 3 entries =
departures 2 + reactivations 1, newest first — Sara
reactivated, Omar left, Sara left. Before any decision the
register is 0 named empty, CSV header only.
"""

import csv
import io
import unittest

from tests.http_helper import HttpDay


class LabelerStatusHistoryPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.sara, _ = self.store.add_labeler("Sara3876")
        self.omar, _ = self.store.add_labeler("Omar3876")
        self.mona, _ = self.store.add_labeler("Mona3876")

    def tearDown(self) -> None:
        self.day.close()

    def test_empty_register_named(self) -> None:
        status, sheet = self.day.get("/labelers/status-history/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable labeler departures and reactivations", sheet)
        self.assertIn("Departures and reactivations 0", sheet)
        self.assertIn("No labeler departure or reactivation", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        status, raw = self.day.get("/labelers/status-history.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)

    def test_register_newest_first(self) -> None:
        day = self.day
        self.store.mark_labeler_left(
            self.sara["id"], "=moved <3876> away", "=Lead <3876>"
        )
        self.store.mark_labeler_left(self.omar["id"], "contract ended", "Mona3876")
        self.store.reactivate_labeler(self.sara["id"], "returned", "Omar3876")

        status, page = day.get("/labelers")
        self.assertEqual(status, 200)
        self.assertIn("/labelers/status-history/print", page)
        self.assertIn("/labelers/status-history.csv", page)

        status, sheet = day.get("/labelers/status-history/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable labeler departures and reactivations", sheet)
        self.assertIn("Departures and reactivations 3", sheet)
        self.assertIn("Departures 2", sheet)
        self.assertIn("Reactivations 1", sheet)
        self.assertIn("Sara3876 active again: returned", sheet)
        self.assertIn("Omar3876 left: contract ended", sheet)
        self.assertIn("Sara3876 left: =moved &lt;3876&gt; away", sheet)
        self.assertIn("=Lead &lt;3876&gt;", sheet)
        self.assertLess(
            sheet.index("Sara3876 active again"),
            sheet.index("Omar3876 left"),
        )
        self.assertLess(sheet.index("Omar3876 left"), sheet.index("Sara3876 left"))
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)

        status, raw = day.get("/labelers/status-history.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            [
                "action",
                "detail",
                "by",
                "when",
                "median_labeler_status_decisions_per_actor",
            ],
        )
        self.assertEqual(len(rows), 1 + 3)
        # Three named actors, one decision each by hand: median 1.00.
        self.assertEqual([r[4] for r in rows[1:]], ["1.00"] * 3)
        self.assertEqual([r[0] for r in rows[1:]], ["reactivated", "left", "left"])
        self.assertEqual(
            [r[2] for r in rows[1:]],
            ["Omar3876", "Mona3876", "'=Lead <3876>"],
        )
        self.assertIn("=moved <3876> away", rows[3][1])


if __name__ == "__main__":
    unittest.main()
