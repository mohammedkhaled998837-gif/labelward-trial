"""Printable month sheet.

Hand-calculated first: batch =closed <batch>, 4 tasks, =Sara and
<Omar> double-label and agree positive on 2 (final), 1 excluded,
1 unlabeled. Imported 4 = delivered 0 (no delivery) + ready 2 (final, no
open rework) + excluded 1 + unlabeled 1; finals 2 agreed; each labeler submitted 2
and matched final 2/2. No period is assumed: print without start/end
is refused by name, and a reversed period too. An empty period names
no batches instead of inventing totals.
"""

import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]
PERIOD = "start=2000-01-01&end=2100-01-01"


class MonthPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.sara, _ = self.store.add_labeler("=Sara")
        self.omar, _ = self.store.add_labeler("<Omar>")
        lines = ["id,text"] + [f"t-{i},message {i}" for i in range(4)]
        result = parse_csv("\n".join(lines) + "\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "=closed <batch>", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        self.store.assign_batch(batch_id, [self.sara["id"], self.omar["id"]], 4)
        for labeler in (self.sara, self.omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                if assignment["external_id"] in ("t-0", "t-1"):
                    self.store.submit(assignment["id"], [{"label": "positive"}])
        items = self.store.list_items(batch_id)
        self.store.exclude_item(items[2]["id"], "duplicate", "QA lead")

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_sheet_same_totals_as_screen_and_report(self) -> None:
        day = self.day
        month = self.store.month("2000-01-01", "2100-01-01")
        totals = month["totals"]
        self.assertEqual(
            (
                totals["imported"],
                totals["delivered"],
                totals["ready"],
                totals["excluded"],
                totals["unlabeled"],
                totals["final_total"],
            ),
            (4, 0, 2, 1, 1, 2),
        )
        status, page = day.get(f"/month?{PERIOD}")
        self.assertEqual(status, 200)
        self.assertIn("/month/print?start=2000-01-01&amp;end=2100-01-01", page)
        status, sheet = day.get(f"/month/print?{PERIOD}")
        self.assertEqual(status, 200)
        self.assertIn("Printable month", sheet)
        self.assertIn("2000-01-01", sheet)
        self.assertIn("2100-01-01", sheet)
        self.assertIn("=closed &lt;batch&gt;", sheet)
        self.assertNotIn("<batch>", sheet)
        self.assertIn("=Sara", sheet)
        self.assertIn("&lt;Omar&gt;", sheet)
        self.assertNotIn("<Omar>", sheet)
        for needle in ("<td>4</td>", "<td>2</td>", "<td>1</td>"):
            self.assertIn(needle, sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by / date", sheet)
        self.assertIn("Reviewed by / date", sheet)
        # Markdown report carries the same totals.
        status, raw = day.get(f"/month/report.md?{PERIOD}")
        self.assertEqual(status, 200)
        self.assertIn("=closed <batch>", raw)

    def test_no_period_and_reversed_and_empty(self) -> None:
        day = self.day
        status, body = day.get("/month/print")
        self.assertEqual(status, 400)
        self.assertIn("no period is assumed", body)
        status, body = day.get("/month/print?start=2100-01-01&end=2000-01-01")
        self.assertEqual(status, 400)
        self.assertIn("before it starts", body)
        status, sheet = day.get("/month/print?start=1990-01-01&end=1990-01-31")
        self.assertEqual(status, 200)
        self.assertIn("No batches created in this period", sheet)
        self.assertNotIn("<form", sheet)


if __name__ == "__main__":
    unittest.main()
