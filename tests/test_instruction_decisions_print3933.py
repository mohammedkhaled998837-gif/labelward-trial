"""Printable instruction decisions register + CSV.

Hand-calculated first: create set "=Tone <3933>" by
"=Lead <3933>" (version 1 in force), add version 2 by Mona3933,
activate version 2 by Karim3933, add version 3 by Dana3933,
withdraw version 3 by Lina3933. The register keeps the trace:
Decisions 5 = Sets created 1 + Versions added 2 + Activated 1 +
Withdrawn 1, newest first — withdrawn, version-added (3),
activated, version-added (2), set-created. Before any decision
the register is 0 named empty, CSV header only.
"""

import csv
import io
import unittest

from tests.http_helper import HttpDay


class InstructionDecisionsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def test_empty_register_named(self) -> None:
        status, sheet = self.day.get("/instructions/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable instruction decisions", sheet)
        self.assertIn("Decisions 0", sheet)
        self.assertIn("No instruction decision has been recorded.", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        status, raw = self.day.get("/instructions/decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)

    def test_register_newest_first(self) -> None:
        day, store = self.day, self.store
        iset = store.create_instruction_set(
            "=Tone <3933>",
            ["positive", "negative"],
            "Label the overall tone.",
            "=Lead <3933>",
        )
        v2 = store.add_instruction_version(
            iset["id"], "Sarcasm is negative.", "sarcasm <3933> cases", "Mona3933"
        )
        store.activate_instruction_version(v2["id"], "Karim3933")
        v3 = store.add_instruction_version(
            iset["id"], "Mixed tone is negative.", "mixed <3933>", "Dana3933"
        )
        store.withdraw_instruction_version(v3["id"], "Lina3933", "duplicate <3933>")

        status, page = day.get("/instructions")
        self.assertEqual(status, 200)
        self.assertIn("/instructions/decisions/print", page)
        self.assertIn("/instructions/decisions.csv", page)

        status, sheet = day.get("/instructions/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable instruction decisions", sheet)
        self.assertIn("Decisions 5", sheet)
        self.assertIn("Sets created 1", sheet)
        self.assertIn("Versions added 2", sheet)
        self.assertIn("Activated 1", sheet)
        self.assertIn("Withdrawn 1", sheet)
        self.assertIn("=Tone &lt;3933&gt; version 1 in force", sheet)
        self.assertIn("=Lead &lt;3933&gt;", sheet)
        self.assertIn("Lina3933", sheet)
        self.assertLess(sheet.index("Lina3933"), sheet.index("Dana3933"))
        self.assertLess(sheet.index("Dana3933"), sheet.index("Karim3933"))
        self.assertLess(sheet.index("Karim3933"), sheet.index("Mona3933"))
        self.assertLess(sheet.index("Mona3933"), sheet.index("=Lead"))
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by / date", sheet)
        self.assertIn("Reviewed by / date", sheet)

        status, raw = day.get("/instructions/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            [
                "action",
                "detail",
                "by",
                "when",
                "median_instruction_decisions_per_actor",
            ],
        )
        self.assertEqual([r[4] for r in rows[1:]], ["1.00"] * 5)
        self.assertEqual(len(rows), 1 + 5)
        self.assertEqual(
            [r[0] for r in rows[1:]],
            [
                "version-withdrawn",
                "version-added",
                "version-activated",
                "version-added",
                "set-created",
            ],
        )
        self.assertEqual(
            [r[2] for r in rows[1:]],
            ["Lina3933", "Dana3933", "Karim3933", "Mona3933", "'=Lead <3933>"],
        )
        self.assertTrue(rows[5][1].startswith("'=Tone <3933>"))


if __name__ == "__main__":
    unittest.main()
