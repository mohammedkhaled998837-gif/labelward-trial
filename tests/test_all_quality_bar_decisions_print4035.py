"""Printable all-batch quality-bar decisions register and CSV.

Hand-calculated first: Alpha4035 bar set 80.00% by "=Lead <4035>",
set 90% by Mona4035, cleared by Karim4035 (cleared detail is
recorded empty); Beta4035 bar set 75.00% by Dana4035. The register
is Decisions 4 = Set 3 + Cleared 1, newest first Dana4035,
Karim4035, Mona4035, Lead, each row naming the batch as recorded
now. Empty is Decisions 0 named, CSV header only. Markup and CSV
formula cells escaped.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]
LEAD = "=Lead <4035>"


class AllQualityBarDecisionsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def batch(self, name: str) -> int:
        result = parse_csv("id,text\nt-1,one\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        return batch_id

    def test_register_across_batches(self) -> None:
        status, sheet = self.day.get("/quality-bar-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable quality-bar decisions", sheet)
        self.assertIn("Decisions 0", sheet)
        self.assertIn("No quality-bar decision has been recorded", sheet)
        self.assertNotIn("<form", sheet)
        status, raw = self.day.get("/quality-bar-decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)

        alpha = self.batch("Alpha4035")
        beta = self.batch("Beta4035")
        self.store.set_quality_bar(alpha, "80", LEAD)
        self.store.set_quality_bar(alpha, "90", "Mona4035")
        self.store.clear_quality_bar(alpha, "Karim4035")
        self.store.set_quality_bar(beta, "75", "Dana4035")

        status, sheet = self.day.get("/quality-bar-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 4 = Set 3 + Cleared 1", sheet)
        for text in (
            "Alpha4035",
            "Beta4035",
            "match-with-final bar 80.00%",
            "match-with-final bar 90.00%",
            "match-with-final bar 75.00%",
            "not recorded",
            "=Lead &lt;4035&gt;",
        ):
            self.assertIn(text, sheet)
        self.assertNotIn("=Lead <4035>", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        order = [
            sheet.index(name) for name in ("Dana4035", "Karim4035", "Mona4035", "Lead")
        ]
        self.assertEqual(order, sorted(order))

        status, page = self.day.get(f"/batch/{alpha}")
        self.assertEqual(status, 200)
        self.assertIn("/quality-bar-decisions/print", page)
        self.assertIn("/quality-bar-decisions.csv", page)

        status, raw = self.day.get("/quality-bar-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            [
                "batch",
                "action",
                "detail",
                "by",
                "when",
                "median_quality_bar_decisions_per_batch",
                "median_all_quality_bar_decisions_per_actor",
            ],
        )
        self.assertEqual([row[5] for row in rows[1:]], ["2.00"] * 4)
        self.assertEqual([row[6] for row in rows[1:]], ["1.00"] * 4)
        self.assertEqual(len(rows), 5)
        self.assertEqual(
            [row[0] for row in rows[1:]],
            ["Beta4035"] + ["Alpha4035"] * 3,
        )
        self.assertEqual(
            [row[1] for row in rows[1:]],
            ["set", "cleared", "set", "set"],
        )
        self.assertEqual(rows[2][2], "not recorded")
        self.assertEqual(
            [row[3] for row in rows[1:]],
            ["Dana4035", "Karim4035", "Mona4035", "'=Lead <4035>"],
        )


if __name__ == "__main__":
    unittest.main()
