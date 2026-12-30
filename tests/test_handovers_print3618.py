"""Printable shift handovers list sheet.

Hand-calculated first: three handovers — =Night standing and
acknowledged with 2 items, 1 done (open 1, done 1, 50.00%);
<Morning> standing, not acknowledged, no items (percent undefined,
never 0); Evening withdrawn "duplicate shift" with 1 open item
named outside the totals. Totals over standing handovers:
handovers 3, standing 2, withdrawn 1, acknowledged 1, open items 1,
done items 1. The CSV carries the same three rows with the formula
shift escaped as '=Night.
"""

import csv
import io
import unittest

from tests.http_helper import HttpDay


class HandoversPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        store = self.day.store
        night = store.create_handover(
            "=Night",
            from_name="Sara",
            to_name="Omar",
            note="two packets left",
            created_by="QA lead",
        )
        first = store.add_handover_item(
            night, "finish packet A", owner="Omar", created_by="Sara"
        )
        store.add_handover_item(
            night, "check packet B", owner="Omar", created_by="Sara"
        )
        store.close_handover_item(night, first, actor="Omar")
        store.acknowledge_handover(night, actor="Omar")
        store.create_handover(
            "<Morning>",
            from_name="Omar",
            to_name="Lina",
            note="quiet shift",
            created_by="QA lead",
        )
        evening = store.create_handover(
            "Evening",
            from_name="Lina",
            to_name="Sara",
            note="written twice",
            created_by="QA lead",
        )
        store.add_handover_item(evening, "stale item", owner="Sara", created_by="Lina")
        store.withdraw_handover(evening, "duplicate shift", "QA lead")

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_sheet_same_handovers_as_screen_and_csv(self) -> None:
        day = self.day
        self.assertEqual(len(self.day.store.list_handovers()), 3)
        status, page = day.get("/handover")
        self.assertEqual(status, 200)
        self.assertIn("/handover/print", page)
        self.assertIn("/handover.csv", page)
        self.assertIn("50.00% done", page)
        status, sheet = day.get("/handover/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable shift handovers", sheet)
        self.assertIn("Handovers 3", sheet)
        self.assertIn("Standing 2", sheet)
        self.assertIn("Withdrawn 1", sheet)
        self.assertIn("Acknowledged 1", sheet)
        self.assertIn("Open items 1", sheet)
        self.assertIn("Done items 1", sheet)
        self.assertIn("=Night", sheet)
        self.assertIn("&lt;Morning&gt;", sheet)
        self.assertNotIn("<Morning>", sheet)
        self.assertIn("50.00% done", sheet)
        self.assertIn("done percent undefined (no standing items)", sheet)
        self.assertIn("withdrawn: duplicate shift", sheet)
        self.assertIn("acknowledged by Omar", sheet)
        self.assertIn("not acknowledged yet", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by / date", sheet)
        self.assertIn("Reviewed by / date", sheet)
        status, raw = day.get("/handover.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            [
                "shift",
                "from",
                "to",
                "state",
                "acknowledged_by",
                "open_items",
                "done_items",
                "done_percent",
                "detail",
                "median_items_per_handover",
                "median_done_percent",
                "median_handovers_per_creator",
            ],
        )
        self.assertEqual(len(rows), 4)
        by_shift = {row[0]: row for row in rows[1:]}
        self.assertEqual(
            by_shift["'=Night"][1:],
            [
                "Sara",
                "Omar",
                "standing",
                "Omar",
                "1",
                "1",
                "50.00",
                "",
                "1.00",
                "50.00",
                "2.00",
            ],
        )
        self.assertEqual(
            by_shift["<Morning>"][1:],
            [
                "Omar",
                "Lina",
                "standing",
                "",
                "0",
                "0",
                "undefined",
                "",
                "1.00",
                "50.00",
                "2.00",
            ],
        )
        self.assertEqual(
            by_shift["Evening"][1:],
            [
                "Lina",
                "Sara",
                "withdrawn",
                "",
                "1",
                "0",
                "0.00",
                "withdrawn: duplicate shift",
                "1.00",
                "50.00",
                "2.00",
            ],
        )

    def test_empty_handovers_sheet_named(self) -> None:
        day = HttpDay()
        try:
            status, sheet = day.get("/handover/print")
            self.assertEqual(status, 200)
            self.assertIn("Handovers 0", sheet)
            self.assertIn("No shift handovers yet.", sheet)
            status, raw = day.get("/handover.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(len(rows), 1)
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
