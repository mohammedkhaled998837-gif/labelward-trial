"""Printable all-batch gold decisions register and CSV.

Hand-calculated first: Alpha4025 add g-4025a by "=Lead <4025>"
(added), import g-4025b by the same lead (imported), assign gold
to Sara4025 and Omar4025 (2 tasks x 2 labelers, assigned),
withdraw g-4025b by Mona4025 with reason "=disputed <4025>"
(withdrawn), restore it by Karim4025 (restored). Beta4025 add
g-4025c by Dana4025 (added). The register is Decisions 6 =
added 2 + imported 1 + assigned 1 + withdrawn 1 + restored 1,
newest first Dana4025, Karim4025, Mona4025, Lead, Lead, Lead,
each row naming the batch as recorded now. Empty is Decisions 0
named, CSV header only. Markup and CSV formula cells escaped.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]
LEAD = "=Lead <4025>"


class AllGoldDecisionsPrintTest(unittest.TestCase):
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
        status, sheet = self.day.get("/gold-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable gold decisions", sheet)
        self.assertIn("Decisions 0", sheet)
        self.assertIn("No gold decision has been recorded", sheet)
        self.assertNotIn("<form", sheet)
        status, raw = self.day.get("/gold-decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)

        sara, _ = self.store.add_labeler("Sara4025")
        omar, _ = self.store.add_labeler("Omar4025")
        alpha = self.batch("Alpha4025")
        beta = self.batch("Beta4025")
        self.store.add_gold_task(alpha, "g-4025a", "one", "positive", LEAD)
        imported = self.store.import_gold_csv(
            alpha,
            b"external_id,text,expected_label\ng-4025b,two,negative\n",
            LEAD,
        )
        self.assertEqual(imported["added"], 1)
        created = self.store.assign_gold(alpha, [sara["id"], omar["id"]], LEAD)
        self.assertEqual(created, 4)
        item_b = next(
            g["item_id"]
            for g in self.store.list_gold(alpha)
            if g["external_id"] == "g-4025b"
        )
        self.store.set_gold_status(
            alpha, item_b, "withdrawn", "Mona4025", "=disputed <4025>"
        )
        self.store.set_gold_status(alpha, item_b, "active", "Karim4025", "settled")
        self.store.add_gold_task(beta, "g-4025c", "three", "positive", "Dana4025")

        status, sheet = self.day.get("/gold-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 6", sheet)
        for text in (
            "added 2",
            "imported 1",
            "assigned 1",
            "withdrawn 1",
            "restored 1",
            "Alpha4025",
            "Beta4025",
            "gold task g-4025a added",
            "=disputed &lt;4025&gt;",
            "=Lead &lt;4025&gt;",
        ):
            self.assertIn(text, sheet)
        self.assertNotIn("=Lead <4025>", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        order = [
            sheet.index(name) for name in ("Dana4025", "Karim4025", "Mona4025", "Lead")
        ]
        self.assertEqual(order, sorted(order))

        status, page = self.day.get(f"/batch/{alpha}")
        self.assertEqual(status, 200)
        self.assertIn("/gold-decisions/print", page)
        self.assertIn("/gold-decisions.csv", page)

        status, raw = self.day.get("/gold-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertTrue(all(row[-1] == "1.00" for row in rows[1:]))
        self.assertEqual(
            rows[0],
            [
                "batch",
                "action",
                "detail",
                "by",
                "when",
                "median_gold_decisions_per_batch",
                "median_all_gold_decisions_per_actor",
            ],
        )
        self.assertEqual(len(rows), 7)
        self.assertEqual(
            [row[0] for row in rows[1:]],
            ["Beta4025"] + ["Alpha4025"] * 5,
        )
        self.assertEqual(
            [row[1] for row in rows[1:]],
            ["added", "restored", "withdrawn", "assigned", "imported", "added"],
        )
        self.assertEqual(
            [row[3] for row in rows[1:]],
            ["Dana4025", "Karim4025", "Mona4025"] + ["'=Lead <4025>"] * 3,
        )


if __name__ == "__main__":
    unittest.main()
