"""Printable shift handover sheet: same record as screen and CSV.

Hand-calculated first: one handover, 5 items; closing 2 and
withdrawing 1 leaves standing 4 = open 2 + done 2, done percent
50.00, withdrawn 1 named outside the counts. An empty handover
shows the percent undefined, never 0. Unknown id prints 404.
"""

import unittest

from tests.http_helper import HttpDay


class HandoverPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def test_printable_handover_sheet(self) -> None:
        store = self.store
        hid = store.create_handover(
            "2027-02-01 night",
            from_name="Sara",
            to_name="Omar",
            note="Batch <b>12</b> waiting",
            created_by="QA lead",
        )
        items = [
            store.add_handover_item(hid, text, owner=owner, created_by="Sara")
            for text, owner in [
                ("Adjudicate leftovers", "Omar"),
                ("Check gold answers", "Omar"),
                ("=Recheck span batch", "Lina"),
                ("Send <i>wage</i> statement", "QA lead"),
                ("Duplicate of closed work", "Lina"),
            ]
        ]
        store.acknowledge_handover(hid, actor="Omar")
        store.close_handover_item(hid, items[0], actor="Omar")
        store.close_handover_item(hid, items[1], actor="Omar")
        store.withdraw_handover_item(
            hid, items[4], reason="already done elsewhere", actor="Sara"
        )
        row = store.get_handover(hid)
        assert row is not None
        self.assertEqual((row["open_count"], row["done_count"]), (2, 2))
        self.assertEqual(row["done_percent"], "50.00")

        status, screen = self.day.get(f"/handover/{hid}")
        self.assertEqual(status, 200)
        self.assertIn(f"/handover/{hid}/print", screen)

        status, sheet = self.day.get(f"/handover/{hid}/print")
        self.assertEqual(status, 200)
        self.assertIn("2027-02-01 night", sheet)
        self.assertIn("Sara", sheet)
        self.assertIn("Omar", sheet)
        self.assertIn("acknowledged by Omar", sheet)
        self.assertIn("50.00%", sheet)
        self.assertIn("withdrawn: already done elsewhere", sheet)
        self.assertIn("=Recheck span batch", sheet)
        self.assertIn("&lt;i&gt;wage&lt;/i&gt;", sheet)
        self.assertIn("&lt;b&gt;12&lt;/b&gt;", sheet)
        self.assertNotIn("<form", sheet)
        self.assertNotIn("<input", sheet)
        self.assertNotIn("<button", sheet)
        self.assertNotIn("<select", sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("no-print", sheet)

        status, csv_text = self.day.get(f"/handover/{hid}.csv")
        self.assertEqual(status, 200)
        self.assertIn("'=Recheck span batch", csv_text)

        empty = store.create_handover(
            "2027-02-02 day",
            from_name="Omar",
            to_name="Sara",
            note="nothing open",
            created_by="QA lead",
        )
        status, sheet = self.day.get(f"/handover/{empty}/print")
        self.assertEqual(status, 200)
        self.assertIn("undefined", sheet)
        self.assertNotIn("0.00%", sheet)
        self.assertIn("not acknowledged yet", sheet)

        status, _ = self.day.get("/handover/999999/print")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
