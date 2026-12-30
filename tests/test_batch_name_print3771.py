"""Printable batch name register sheet and CSV for one batch.

Hand-calculated first: batch "=Names <3771>" renamed by
"=Lead <3771>" to "Names two", then by Mona to "Names final".
The register carries Renames 2, Renamers 2, current name
"Names final", newest first (Mona's row before Lead's), each
detail as recorded (old -> new). The companion batch was never
renamed: Renames 0 named, CSV header + current row only. Markup
escaped on the sheet, CSV formula cells escaped. Both read the
same list_events rows as the batch screen's event log, filtered
to batch_renamed.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from labelward.store import Store
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def make_batch(store: Store, name: str) -> int:
    result = parse_csv("id,text\nt-1,one\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    return int(batch_id)


class BatchNamePrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.main = make_batch(self.store, "=Names <3771>")
        self.companion = make_batch(self.store, "Names companion")
        self.store.rename_batch(self.main, "Names two", "=Lead <3771>")
        self.store.rename_batch(self.main, "Names final", "Mona")

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_register_same_rows_as_event_log(self) -> None:
        day = self.day
        events = [
            e
            for e in self.store.list_events(
                self.main, self.store.count_events(self.main)
            )
            if e["kind"] == "batch_renamed"
        ]
        self.assertEqual(len(events), 2)
        self.assertEqual(events[0]["actor"], "Mona")

        status, page = day.get(f"/batch/{self.main}")
        self.assertEqual(status, 200)
        self.assertIn("Correct this batch", page)
        self.assertIn(f"/batch/{self.main}/name-history/print", page)
        self.assertIn(f"/batch/{self.main}/name-history.csv", page)

        status, sheet = day.get(f"/batch/{self.main}/name-history/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable batch name history", sheet)
        for text in (
            "Names final",
            "Renames 2",
            "Renamers 2",
            "Mona",
            "=Lead &lt;3771&gt;",
            "Names two",
        ):
            self.assertIn(text, sheet)
        self.assertLess(sheet.index("Mona"), sheet.index("=Lead"))
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)

        status, raw = day.get(f"/batch/{self.main}/name-history.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            ["state", "detail", "renamed_by", "when", "median_renames_per_renamer"],
        )
        self.assertEqual(rows[1][0], "current")
        self.assertEqual(rows[1][1], "Names final")
        self.assertEqual(len(rows), 1 + 1 + 2)
        self.assertEqual(rows[2][2], "Mona")
        self.assertEqual(rows[3][2], "'=Lead <3771>")
        self.assertIn("'=Names <3771>", rows[3][1])

    def test_never_renamed_and_unknown(self) -> None:
        day = self.day
        status, sheet = day.get(f"/batch/{self.companion}/name-history/print")
        self.assertEqual(status, 200)
        self.assertIn("Renames 0", sheet)
        self.assertIn("never been renamed", sheet)
        status, raw = day.get(f"/batch/{self.companion}/name-history.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1], ["current", "Names companion", "", "", "undefined"])
        for suffix in ("name-history/print", "name-history.csv"):
            status, _ = day.get(f"/batch/999999/{suffix}")
            self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
