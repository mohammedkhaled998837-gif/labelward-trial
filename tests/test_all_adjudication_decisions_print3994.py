"""Printable all-batch adjudication decisions register and CSV.

Hand-calculated first: batch A t-1 adjudicated positive by
"=Lead <3994>" reason "=clear <3994>", t-2 adjudicated negative
by Mona3994 then undone by Karim3994; batch B t-1 adjudicated
positive by Dana3994. The register is Decisions 4 = adjudicated 3
+ undone 1, newest first Dana/Karim/Mona/Lead, each row naming
the batch as recorded now, the recorded detail, and who decided.
Empty is Decisions 0 named, CSV header only. Markup is escaped
and CSV formula cells are escaped.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class AllAdjudicationDecisionsPrintTest(unittest.TestCase):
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
        items = {
            row["external_id"]: row["id"] for row in self.store.list_items(batch_id)
        }
        return batch_id, items

    def test_register_across_batches(self) -> None:
        status, sheet = self.day.get("/adjudication-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable adjudication decisions", sheet)
        self.assertIn("Decisions 0", sheet)
        self.assertIn("No adjudication decision has been recorded", sheet)
        self.assertNotIn("<form", sheet)
        status, raw = self.day.get("/adjudication-decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)

        batch_a, items_a = self.batch("Alpha3994")
        _, items_b = self.batch("Beta3994")
        self.store.adjudicate(
            items_a["t-1"],
            [{"label": "positive", "bbox": None, "coord": None}],
            "=clear <3994>",
            "=Lead <3994>",
        )
        self.store.adjudicate(
            items_a["t-2"],
            [{"label": "negative", "bbox": None, "coord": None}],
            "clear complaint",
            "Mona3994",
        )
        self.assertTrue(self.store.undo_adjudication(items_a["t-2"], "Karim3994"))
        self.store.adjudicate(
            items_b["t-1"],
            [{"label": "positive", "bbox": None, "coord": None}],
            "checked by hand",
            "Dana3994",
        )

        status, sheet = self.day.get("/adjudication-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 4", sheet)
        self.assertIn("Adjudicated 3", sheet)
        self.assertIn("Undone 1", sheet)
        self.assertIn("Alpha3994", sheet)
        self.assertIn("Beta3994", sheet)
        self.assertIn("=Lead &lt;3994&gt;", sheet)
        self.assertIn("=clear &lt;3994&gt;", sheet)
        self.assertNotIn("=Lead <3994>", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        order = [
            sheet.index(name)
            for name in (">Dana3994<", ">Karim3994<", ">Mona3994<", "Lead")
        ]
        self.assertEqual(order, sorted(order))

        status, page = self.day.get(f"/batch/{batch_a}")
        self.assertEqual(status, 200)
        self.assertIn("/adjudication-decisions/print", page)
        self.assertIn("/adjudication-decisions.csv", page)

        status, raw = self.day.get("/adjudication-decisions.csv")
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
                "median_adjudication_decisions_per_batch",
                "median_all_adjudication_decisions_per_actor",
            ],
        )
        self.assertEqual(len(rows), 5)
        self.assertEqual([row[6] for row in rows[1:]], ["1.00"] * 4)
        self.assertEqual(
            [row[0] for row in rows[1:]],
            ["adjudicated", "undone", "adjudicated", "adjudicated"],
        )
        self.assertEqual(
            [row[3] for row in rows[1:]],
            ["Dana3994", "Karim3994", "Mona3994", "'=Lead <3994>"],
        )
        self.assertIn("=clear <3994>", rows[4][2])


if __name__ == "__main__":
    unittest.main()
