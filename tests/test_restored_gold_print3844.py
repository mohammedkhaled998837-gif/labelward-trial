"""Printable restored gold tasks register sheet and CSV per batch.

Hand-calculated first: 3 gold tasks g-3844a/b/c. Withdraw a and b,
then restore a by =Lead <3844> with reason "=guideline <3844>
clarified", then restore b by Mona3844 with reason "expected answer
confirmed". The register lists Restored gold tasks 2, newest first:
"gold task g-3844b active: expected answer confirmed" (Mona3844)
before "gold task g-3844a active: =guideline <3844> clarified"
(=Lead <3844>). The companion batch restored nothing: 0 named
empty, CSV header only. Both read the same list_events rows as the
batch screen's event log, filtered to gold_restored.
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
    assert batch_id is not None
    return int(batch_id)


class RestoredGoldPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.main = make_batch(self.store, "Restored main")
        self.companion = make_batch(self.store, "Restored companion")
        items = {}
        for ext, expected in (
            ("g-3844a", "positive"),
            ("g-3844b", "negative"),
            ("g-3844c", "positive"),
        ):
            items[ext] = self.store.add_gold_task(
                self.main, ext, f"text {ext}", expected, "QA lead"
            )
        for ext in ("g-3844a", "g-3844b"):
            self.store.set_gold_status(
                self.main, items[ext], "withdrawn", "QA lead", "disputed"
            )
        self.store.set_gold_status(
            self.main,
            items["g-3844a"],
            "active",
            "=Lead <3844>",
            "=guideline <3844> clarified",
        )
        self.store.set_gold_status(
            self.main,
            items["g-3844b"],
            "active",
            "Mona3844",
            "expected answer confirmed",
        )

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_register_newest_first(self) -> None:
        day = self.day
        events = [
            e
            for e in self.store.list_events(
                self.main, self.store.count_events(self.main)
            )
            if e["kind"] == "gold_restored"
        ]
        self.assertEqual(len(events), 2)
        self.assertTrue(events[0]["detail"].startswith("gold task g-3844b active"))

        status, page = day.get(f"/batch/{self.main}/gold")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{self.main}/restored-gold/print", page)
        self.assertIn(f"/batch/{self.main}/restored-gold.csv", page)

        status, sheet = day.get(f"/batch/{self.main}/restored-gold/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable restored gold tasks", sheet)
        self.assertIn("Restored gold tasks 2", sheet)
        self.assertIn("Median restored gold tasks per actor: 1.00", sheet)
        self.assertIn("gold task g-3844b active: expected answer confirmed", sheet)
        self.assertIn(
            "gold task g-3844a active: =guideline &lt;3844&gt; clarified",
            sheet,
        )
        self.assertIn("Mona3844", sheet)
        self.assertIn("=Lead &lt;3844&gt;", sheet)
        self.assertLess(
            sheet.index("gold task g-3844b active"),
            sheet.index("gold task g-3844a active"),
        )
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)

        status, raw = day.get(f"/batch/{self.main}/restored-gold.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            ["detail", "restored_by", "when", "median_restored_gold_per_actor"],
        )
        self.assertEqual(len(rows), 1 + 2)
        self.assertTrue(rows[1][0].startswith("gold task g-3844b active"))
        self.assertTrue(rows[2][0].startswith("gold task g-3844a active"))
        self.assertEqual([r[1] for r in rows[1:]], ["Mona3844", "'=Lead <3844>"])
        self.assertEqual([r[3] for r in rows[1:]], ["1.00", "1.00"])

    def test_empty_and_unknown(self) -> None:
        day = self.day
        status, sheet = day.get(f"/batch/{self.companion}/restored-gold/print")
        self.assertEqual(status, 200)
        self.assertIn("Restored gold tasks 0", sheet)
        self.assertIn("Median restored gold tasks per actor: undefined", sheet)
        self.assertIn("No gold task has been restored", sheet)
        status, raw = day.get(f"/batch/{self.companion}/restored-gold.csv")
        self.assertEqual(status, 200)
        self.assertEqual(
            list(csv.reader(io.StringIO(raw))),
            [["detail", "restored_by", "when", "median_restored_gold_per_actor"]],
        )
        for path in (
            "/batch/999999/restored-gold/print",
            "/batch/999999/restored-gold.csv",
        ):
            status, _ = day.get(path)
            self.assertEqual(status, 404, path)


if __name__ == "__main__":
    unittest.main()
