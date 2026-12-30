"""Printable gold events register and CSV for one batch.

Hand-calculated first: labels positive / negative. Add g-3842a by
"=Lead <3842>" (gold_added), import g-3842b and g-3842c by the
same lead (gold_imported), assign gold to Sara and Omar (3 tasks
x 2 labelers = 6 assignments, gold_assigned), withdraw g-3842c by
the lead with reason "=disputed <3842>" (gold_withdrawn), restore
it by Mona3842 with reason "settled" (gold_restored). The register
reads the same list_events rows as the batch screen's event log,
filtered to the five gold kinds: Gold events 5 = added 1 +
imported 1 + assigned 1 + withdrawn 1 + restored 1, newest first.
The companion batch has no gold decisions: Gold events 0 named,
CSV header only. Markup escaped on the sheet, CSV formula cells
escaped.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from labelward.store import Store
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]
LEAD = "=Lead <3842>"


def make_batch(store: Store, name: str) -> int:
    result = parse_csv("id,text\nt-1,one\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    assert batch_id is not None
    return int(batch_id)


class GoldEventsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        for name in ("Sara", "Omar"):
            self.store.add_labeler(name)
        self.labelers = {e["name"]: e["id"] for e in self.store.list_labelers()}
        self.main = make_batch(self.store, "=GoldEvents <3842>")
        self.companion = make_batch(self.store, "Gold events companion")
        self.store.add_gold_task(self.main, "g-3842a", "one", "positive", LEAD)
        imported = self.store.import_gold_csv(
            self.main,
            b"external_id,text,expected_label\n"
            b"g-3842b,two,negative\n"
            b"g-3842c,three,positive\n",
            LEAD,
        )
        self.assertEqual(imported["added"], 2)
        created = self.store.assign_gold(
            self.main, [self.labelers["Sara"], self.labelers["Omar"]], LEAD
        )
        self.assertEqual(created, 6)
        item_c = next(
            g["item_id"]
            for g in self.store.list_gold(self.main)
            if g["external_id"] == "g-3842c"
        )
        self.store.set_gold_status(
            self.main, item_c, "withdrawn", LEAD, "=disputed <3842>"
        )
        self.store.set_gold_status(self.main, item_c, "active", "Mona3842", "settled")

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_register_same_events_as_log(self) -> None:
        day = self.day
        kinds = [
            e["kind"]
            for e in self.store.list_events(
                self.main, self.store.count_events(self.main)
            )
            if e["kind"].startswith("gold_")
        ]
        self.assertEqual(
            kinds,
            [
                "gold_restored",
                "gold_withdrawn",
                "gold_assigned",
                "gold_imported",
                "gold_added",
            ],
        )

        status, page = day.get(f"/batch/{self.main}/gold")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{self.main}/gold-events/print", page)
        self.assertIn(f"/batch/{self.main}/gold-events.csv", page)

        status, sheet = day.get(f"/batch/{self.main}/gold-events/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable gold events", sheet)
        for text in (
            "Gold events 5",
            "added 1",
            "imported 1",
            "assigned 1",
            "withdrawn 1",
            "restored 1",
            "gold task g-3842a added",
            "2 gold tasks imported",
            "6 gold assignments created",
            "gold task g-3842c withdrawn: =disputed &lt;3842&gt;",
            "gold task g-3842c active: settled",
            "=Lead &lt;3842&gt;",
            "Mona3842",
        ):
            self.assertIn(text, sheet)
        order = [
            sheet.index(kind)
            for kind in (
                "gold_restored",
                "gold_withdrawn",
                "gold_assigned",
                "gold_imported",
                "gold_added",
            )
        ]
        self.assertEqual(order, sorted(order))
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)

        status, raw = day.get(f"/batch/{self.main}/gold-events.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            [
                "action",
                "detail",
                "actor",
                "when",
                "median_gold_events_per_actor",
            ],
        )
        self.assertEqual(len(rows), 1 + 5)
        # Lead recorded four events and Mona3842 one: (1 + 4) / 2.
        self.assertEqual([row[4] for row in rows[1:]], ["2.50"] * 5)
        self.assertEqual(
            [row[0] for row in rows[1:]],
            [
                "gold_restored",
                "gold_withdrawn",
                "gold_assigned",
                "gold_imported",
                "gold_added",
            ],
        )
        self.assertEqual(rows[1][1], "gold task g-3842c active: settled")
        self.assertEqual(rows[1][2], "Mona3842")
        self.assertEqual(rows[2][1], "gold task g-3842c withdrawn: =disputed <3842>")
        self.assertEqual(rows[2][2], "'=Lead <3842>")

    def test_no_gold_events_and_unknown(self) -> None:
        day = self.day
        status, sheet = day.get(f"/batch/{self.companion}/gold-events/print")
        self.assertEqual(status, 200)
        self.assertIn("Gold events 0", sheet)
        self.assertIn("No gold decisions", sheet)
        status, raw = day.get(f"/batch/{self.companion}/gold-events.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows,
            [
                [
                    "action",
                    "detail",
                    "actor",
                    "when",
                    "median_gold_events_per_actor",
                ]
            ],
        )
        for suffix in ("gold-events/print", "gold-events.csv"):
            status, _ = day.get(f"/batch/999999/{suffix}")
            self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
