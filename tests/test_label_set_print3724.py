"""Printable label set register sheet and CSV for one batch.

Hand-calculated first: batch labels positive/negative/neutral;
add "=mixed <3724>" by "=Lead <3724>", rename neutral -> "unsure"
by Lead, remove the unused "=mixed <3724>" with no actor. Current
labels 3 in set order (positive, negative, unsure); changes 3 =
added 1 + renamed 1 + removed 1, newest first (removed, renamed,
added); the removed change's actor is named "not recorded".
Markup escaped on the sheet, CSV formula cells escaped. The
companion batch is untouched: current 3, changes 0 named empty,
CSV carries its 3 current rows only. Both read the same batch
label_set and label-change events as the batch screen.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from labelward.store import Store
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral"]


def make_batch(store: Store, name: str) -> int:
    result = parse_csv("id,text\n1,one\n2,two\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    return int(batch_id)


class LabelSetPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.main = make_batch(self.store, "Label set main")
        self.companion = make_batch(self.store, "Label set companion")
        self.store.add_label(self.main, "=mixed <3724>", "=Lead <3724>")
        self.store.rename_label(self.main, "neutral", "unsure", "Lead")
        self.assertTrue(self.store.remove_label(self.main, "=mixed <3724>"))

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_label_set_same_rows_as_screen(self) -> None:
        day = self.day
        status, page = day.get(f"/batch/{self.main}")
        self.assertEqual(status, 200)
        self.assertIn("Label set", page)
        self.assertIn("positive, negative, unsure", page)
        self.assertIn(f"/batch/{self.main}/label-set/print", page)
        self.assertIn(f"/batch/{self.main}/label-set.csv", page)

        status, sheet = day.get(f"/batch/{self.main}/label-set/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable label set", sheet)
        for text in (
            "Label set main",
            "Current labels 3",
            "Changes 3",
            "added 1",
            "renamed 1",
            "removed 1",
            "positive",
            "negative",
            "unsure",
            "=mixed &lt;3724&gt;",
            "=Lead &lt;3724&gt;",
            "not recorded",
        ):
            self.assertIn(text, sheet)
        # Changes newest first: removed, then renamed, then added.
        self.assertLess(sheet.index("label_removed"), sheet.index("label_renamed"))
        self.assertLess(sheet.index("label_renamed"), sheet.index("label_added"))
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)

        status, raw = day.get(f"/batch/{self.main}/label-set.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1 + 3 + 3)
        self.assertEqual([r[1] for r in rows[1:4]], ["positive", "negative", "unsure"])
        self.assertEqual(
            [r[0] for r in rows[4:]],
            ["label_removed", "label_renamed", "label_added"],
        )
        # Two named actors, one change each: median 1.00 by hand.
        self.assertEqual(rows[0][4], "median_label_set_changes_per_actor")
        self.assertEqual([r[4] for r in rows[1:]], ["1.00"] * 6)
        flat = [cell for row in rows for cell in row]
        self.assertIn("'=mixed <3724>", flat)
        self.assertIn("'=Lead <3724>", flat)

    def test_untouched_batch_and_unknown(self) -> None:
        day = self.day
        status, sheet = day.get(f"/batch/{self.companion}/label-set/print")
        self.assertEqual(status, 200)
        self.assertIn("Current labels 3", sheet)
        self.assertIn("Changes 0", sheet)
        self.assertIn("No label set changes yet", sheet)
        status, raw = day.get(f"/batch/{self.companion}/label-set.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1 + 3)
        self.assertEqual([r[4] for r in rows[1:]], ["undefined"] * 3)
        for path in ("/batch/999999/label-set/print", "/batch/999999/label-set.csv"):
            status, _ = day.get(path)
            self.assertEqual(status, 404, path)


if __name__ == "__main__":
    unittest.main()
