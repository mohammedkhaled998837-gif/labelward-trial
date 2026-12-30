"""Printable training decisions register + CSV.

Hand-calculated first from the after-report fixture: create
"=Drill <3916>" for Omar by "=Lead <3916>", cancel it by
Mona3916, reopen it by Karim3916 (reopening clears the cancelled
fields on the session row), create "Sara drill 3916" for Sara by
Mona3916, cancel it by Dana3916. The register keeps the trace:
Decisions 5 = Created 2 + Cancelled 2 + Reopened 1, newest
first — cancelled Sara drill, created Sara drill, reopened
=Drill, cancelled =Drill, created =Drill. Before any decision
the register is 0 named empty, CSV header only.
"""

import csv
import io
import unittest

from tests.http_helper import HttpDay
from tests.test_after_report import build


class TrainingDecisionsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def test_empty_register_named(self) -> None:
        status, sheet = self.day.get("/training/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable training decisions", sheet)
        self.assertIn("Decisions 0", sheet)
        self.assertIn("No training decision has been recorded.", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        status, raw = self.day.get("/training/decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)

    def test_register_newest_first(self) -> None:
        day, store = self.day, self.store
        ctx = build(store)
        drill = store.create_training_session(
            ctx["omar"]["id"], "=Drill <3916>", "return bar", 75, "=Lead <3916>"
        )
        store.cancel_training_session(drill["id"], "Mona3916", "wrong scope")
        store.reopen_training_session(drill["id"], "Karim3916", "scope confirmed")
        sara = store.create_training_session(
            ctx["sara"]["id"], "Sara drill 3916", "bar", 50, "Mona3916"
        )
        store.cancel_training_session(sara["id"], "Dana3916", "duplicate")

        status, page = day.get("/training")
        self.assertEqual(status, 200)
        self.assertIn("/training/decisions/print", page)
        self.assertIn("/training/decisions.csv", page)

        status, sheet = day.get("/training/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable training decisions", sheet)
        self.assertIn("Decisions 5", sheet)
        self.assertIn("Created 2", sheet)
        self.assertIn("Cancelled 2", sheet)
        self.assertIn("Reopened 1", sheet)
        self.assertIn("=Drill &lt;3916&gt;", sheet)
        self.assertIn("Sara drill 3916", sheet)
        self.assertIn("Dana3916", sheet)
        self.assertIn("=Lead &lt;3916&gt;", sheet)
        self.assertLess(sheet.index("Dana3916"), sheet.index("Karim3916"))
        self.assertLess(sheet.index("Karim3916"), sheet.index("=Lead"))
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by / date", sheet)
        self.assertIn("Reviewed by / date", sheet)

        status, raw = day.get("/training/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            ["action", "detail", "by", "when", "median_training_decisions_per_actor"],
        )
        self.assertEqual(len(rows), 1 + 5)
        # Actor counts by hand: Lead 1, Mona 2, Karim 1, Dana 1;
        # sorted 1/1/1/2, the median is 1.00 on every row.
        self.assertEqual([r[4] for r in rows[1:]], ["1.00"] * 5)
        self.assertEqual(
            [r[0] for r in rows[1:]],
            ["cancelled", "created", "reopened", "cancelled", "created"],
        )
        self.assertEqual(
            [r[2] for r in rows[1:]],
            ["Dana3916", "Mona3916", "Karim3916", "Mona3916", "'=Lead <3916>"],
        )
        self.assertTrue(rows[4][1].startswith("'=Drill <3916>"))
        self.assertTrue(rows[5][1].startswith("'=Drill <3916>"))


if __name__ == "__main__":
    unittest.main()
