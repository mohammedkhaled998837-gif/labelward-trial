"""Printable handover decisions register + CSV.

Hand-calculated first: create handover shift "=Night <3895>"
Sara3895 -> Omar3895 written by "=Lead <3895>", create
"Day3895" Mona3895 -> Karim3895 by Mona3895, withdraw the
night handover by Dana3895 with a reason, then restore it by
Lina3895 with a reason. Restoring clears the withdrawn fields
on the handover row, so the register is the paper trace:
3 decisions = Created 2 + Withdrawn 1, newest first —
withdrawn =Night, created Day3895, created =Night. Before any
decision the register is 0 named empty, CSV header only.
"""

import csv
import io
import unittest

from tests.http_helper import HttpDay


class HandoverDecisionsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def test_empty_register_named(self) -> None:
        status, sheet = self.day.get("/handover/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable handover decisions", sheet)
        self.assertIn("Decisions 0", sheet)
        self.assertIn("No handover creation or withdrawal", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        status, raw = self.day.get("/handover/decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)

    def test_register_newest_first(self) -> None:
        day = self.day
        night = self.store.create_handover(
            "=Night <3895>",
            from_name="Sara3895",
            to_name="Omar3895",
            note="watch the queue",
            created_by="=Lead <3895>",
        )
        self.store.create_handover(
            "Day3895",
            from_name="Mona3895",
            to_name="Karim3895",
            note="all clear",
            created_by="Mona3895",
        )
        self.store.withdraw_handover(night, "wrong shift", "Dana3895")
        self.store.restore_handover(night, "shift confirmed", "Lina3895")

        status, page = day.get("/handover")
        self.assertEqual(status, 200)
        self.assertIn("/handover/decisions/print", page)
        self.assertIn("/handover/decisions.csv", page)

        status, sheet = day.get("/handover/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable handover decisions", sheet)
        self.assertIn("Decisions 3", sheet)
        self.assertIn("Created 2", sheet)
        self.assertIn("Withdrawn 1", sheet)
        self.assertIn("=Night &lt;3895&gt;", sheet)
        self.assertIn("Day3895", sheet)
        self.assertIn("Dana3895", sheet)
        self.assertIn("=Lead &lt;3895&gt;", sheet)
        self.assertLess(sheet.index("Dana3895"), sheet.index("Day3895"))
        self.assertLess(sheet.index("Day3895"), sheet.index("=Lead"))
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)

        status, raw = day.get("/handover/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            ["action", "shift", "by", "when", "median_handover_decisions_per_actor"],
        )
        self.assertEqual(len(rows), 1 + 3)
        # Actor counts by hand: Lead 1, Mona 1, Dana 1; sorted
        # 1/1/1, the median is 1.00 on every row.
        self.assertEqual([r[4] for r in rows[1:]], ["1.00"] * 3)
        self.assertEqual([r[0] for r in rows[1:]], ["withdrawn", "created", "created"])
        self.assertEqual(
            [r[2] for r in rows[1:]],
            ["Dana3895", "Mona3895", "'=Lead <3895>"],
        )
        self.assertEqual(rows[1][1], "'=Night <3895>")
        self.assertEqual(rows[3][1], "'=Night <3895>")


if __name__ == "__main__":
    unittest.main()
