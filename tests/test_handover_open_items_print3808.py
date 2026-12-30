"""Printable open handover items register and CSV.

Hand-calculated first: empty register is Open items 0 named empty,
CSV header only. Handover "=Night <3808>" Lina to Yara carries
"=Check <3808> gold" (owner =Yara <3808>, open), "Send summary3808"
(owner Omar, done) and "Old note3808" (owner Yara, withdrawn).
Handover "Morning3808" Omar to Sara carries "Review drift3808"
(owner Sara, open) and is then withdrawn. The register therefore
shows Open items 1, Owners 1, standing handovers 1, withdrawn
handovers 1 named outside, done 1, withdrawn items 1, and only the
gold row; markup escaped, CSV header + 1 row formula-escaped.
Closing the gold item moves the register to Open items 0.
"""

import csv
import io
import unittest

from tests.http_helper import HttpDay


class HandoverOpenItemsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def test_open_items_register_same_record(self) -> None:
        day, store = self.day, self.store
        status, page = day.get("/handover")
        self.assertEqual(status, 200)
        self.assertIn("/handover/open-items/print", page)
        self.assertIn("/handover/open-items.csv", page)

        status, sheet = day.get("/handover/open-items/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable open handover items", sheet)
        self.assertIn("Open items 0", sheet)
        self.assertIn("No open handover items", sheet)
        self.assertNotIn("<form", sheet)
        status, raw = day.get("/handover/open-items.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows,
            [
                [
                    "shift",
                    "from",
                    "to",
                    "item",
                    "owner",
                    "written_by",
                    "written_at",
                    "median_open_items_per_owner",
                ]
            ],
        )

        night = store.create_handover(
            "=Night <3808>",
            from_name="Lina",
            to_name="Yara",
            note="night note",
            created_by="Lina",
        )
        gold = store.add_handover_item(
            night, "=Check <3808> gold", owner="=Yara <3808>", created_by="Lina"
        )
        summary = store.add_handover_item(
            night, "Send summary3808", owner="Omar", created_by="Lina"
        )
        old = store.add_handover_item(
            night, "Old note3808", owner="Yara", created_by="Lina"
        )
        store.close_handover_item(night, summary, actor="Omar")
        store.withdraw_handover_item(night, old, "stale3808", "Lina")
        morning = store.create_handover(
            "Morning3808",
            from_name="Omar",
            to_name="Sara",
            note="morning note",
            created_by="Omar",
        )
        store.add_handover_item(
            morning, "Review drift3808", owner="Sara", created_by="Omar"
        )
        store.withdraw_handover(morning, "duplicate3808", "Omar")

        status, sheet = day.get("/handover/open-items/print")
        self.assertEqual(status, 200)
        self.assertIn("Open items 1", sheet)
        self.assertIn("Owners 1", sheet)
        self.assertIn("Standing handovers 1", sheet)
        self.assertIn("Withdrawn handovers 1", sheet)
        self.assertIn("Done items 1", sheet)
        self.assertIn("Withdrawn items 1", sheet)
        self.assertIn("=Check &lt;3808&gt; gold", sheet)
        self.assertIn("=Yara &lt;3808&gt;", sheet)
        self.assertIn("=Night &lt;3808&gt;", sheet)
        self.assertNotIn("Send summary3808", sheet)
        self.assertNotIn("Old note3808", sheet)
        self.assertNotIn("Review drift3808", sheet)
        self.assertNotIn("<form", sheet)
        for tag in ("<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)

        status, raw = day.get("/handover/open-items.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0][-1], "median_open_items_per_owner")
        self.assertEqual(rows[1][-1], "1.00")
        self.assertIn("'=Check <3808> gold", rows[1])
        self.assertIn("'=Yara <3808>", rows[1])
        self.assertIn("'=Night <3808>", rows[1])

        store.close_handover_item(night, gold, actor="Yara")
        status, sheet = day.get("/handover/open-items/print")
        self.assertEqual(status, 200)
        self.assertIn("Open items 0", sheet)
        self.assertIn("No open handover items", sheet)
        status, raw = day.get("/handover/open-items.csv")
        self.assertEqual(len(list(csv.reader(io.StringIO(raw)))), 1)


if __name__ == "__main__":
    unittest.main()
