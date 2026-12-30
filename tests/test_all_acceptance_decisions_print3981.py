"""Printable all-batch acceptance decisions register and CSV.

Hand-calculated first: batch A t-1 accepted by "=Lead <3981>" with
reason "=clear <3981>", t-2 accepted by Mona3981 then undone by
Karim3981; batch B t-1 accepted by Dana3981. The register is
Decisions 4 = accepted 3 + undone 1, newest first
Dana/Karim/Mona/Lead, each row naming the batch as recorded now,
the recorded detail, and who decided. Empty is Decisions 0 named,
CSV header only. Markup is escaped and CSV formula cells are
escaped. Medians by hand from these rows: per batch Alpha 3 and
Beta 1, sorted 1, 3, middle two (1 + 3) / 2 = 2.00; per actor
Lead, Mona, Karim and Dana 1 each, sorted 1, 1, 1, 1, middle
two (1 + 1) / 2 = 1.00.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class AllAcceptanceDecisionsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def batch(self, name: str) -> tuple[int, dict[str, int]]:
        result = parse_csv("id,text\nt-1,one\nt-2,two\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        sara, _ = self.store.add_labeler(f"Sara-{name}")
        omar, _ = self.store.add_labeler(f"Omar-{name}")
        self.store.assign_batch(batch_id, [sara["id"], omar["id"]], 0)
        items = {
            row["external_id"]: row["id"] for row in self.store.list_items(batch_id)
        }
        for external in ("t-1", "t-2"):
            assignment = self.store.db.execute(
                "SELECT id FROM assignments WHERE item_id = ?",
                (items[external],),
            ).fetchone()
            self.store.submit(int(assignment["id"]), [{"label": "positive"}])
        return batch_id, items

    def test_register_across_batches(self) -> None:
        status, sheet = self.day.get("/acceptance-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable acceptance decisions", sheet)
        self.assertIn("Decisions 0", sheet)
        self.assertIn("No acceptance decision has been recorded", sheet)
        self.assertNotIn("<form", sheet)
        status, raw = self.day.get("/acceptance-decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)

        batch_a, items_a = self.batch("Alpha3981")
        _, items_b = self.batch("Beta3981")
        self.store.accept_single(items_a["t-1"], "=Lead <3981>", "=clear <3981>")
        self.store.accept_single(items_a["t-2"], "Mona3981", "single is clear")
        self.assertTrue(self.store.undo_accept_single(items_a["t-2"], "Karim3981"))
        self.store.accept_single(items_b["t-1"], "Dana3981", "checked by hand")

        status, sheet = self.day.get("/acceptance-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 4", sheet)
        self.assertIn("Accepted 3", sheet)
        self.assertIn("Undone 1", sheet)
        # Hand: batches 3 and 1 -> (1 + 3) / 2 = 2.00; four
        # actors at 1 each -> (1 + 1) / 2 = 1.00.
        self.assertIn("Median acceptance decisions per batch: 2.00", sheet)
        self.assertIn(
            "Median acceptance decisions per actor across batches: 1.00", sheet
        )
        self.assertIn("Alpha3981", sheet)
        self.assertIn("Beta3981", sheet)
        self.assertIn("=Lead &lt;3981&gt;", sheet)
        self.assertIn("=clear &lt;3981&gt;", sheet)
        self.assertNotIn("=Lead <3981>", sheet)
        self.assertNotIn("<form", sheet)
        self.assertNotIn("<input", sheet)
        self.assertNotIn("<button", sheet)
        order = [
            sheet.index(name) for name in ("Dana3981", "Karim3981", "Mona3981", "Lead")
        ]
        self.assertEqual(order, sorted(order))

        status, page = self.day.get(f"/batch/{batch_a}")
        self.assertEqual(status, 200)
        self.assertIn("/acceptance-decisions/print", page)
        self.assertIn("/acceptance-decisions.csv", page)

        status, raw = self.day.get("/acceptance-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            [
                "action",
                "batch",
                "detail",
                "by",
                "when",
                "median_acceptance_decisions_per_batch",
                "median_all_acceptance_decisions_per_actor",
            ],
        )
        self.assertEqual(len(rows), 5)
        # Hand: (1 + 3) / 2 = 2.00 per batch, (1 + 1) / 2 = 1.00
        # per actor, on every row.
        self.assertEqual([row[5] for row in rows[1:]], ["2.00"] * 4)
        self.assertEqual([row[6] for row in rows[1:]], ["1.00"] * 4)
        self.assertEqual(
            [row[0] for row in rows[1:]],
            ["accepted", "undone", "accepted", "accepted"],
        )
        self.assertEqual(
            [row[3] for row in rows[1:]],
            ["Dana3981", "Karim3981", "Mona3981", "'=Lead <3981>"],
        )
        self.assertEqual(rows[4][2], "task t-1 \u2014 =clear <3981>")


if __name__ == "__main__":
    unittest.main()
