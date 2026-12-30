"""Printable repeated-errors sheet and CSV.

Hand-calculated first: =Sara and <Omar> double-label 4 tasks in
batch =err <batch> (labels positive/negative/neutral).
t-0 Sara neutral, Omar negative -> adjudicated negative:
    Sara error neutral -> negative (1).
t-1 Sara neutral, Omar positive -> adjudicated positive:
    Sara error neutral -> positive (1).
t-2 Sara positive, Omar neutral -> adjudicated positive:
    Omar error neutral -> positive (1).
t-3 both positive -> agreed final, no error.
Total errors 3 in 3 patterns of count 1; uncategorised 3 of 3.
After recording cause "guideline gap" on Sara neutral -> negative:
uncategorised 2 of 3, cause counts guideline gap / =Sara = 1.
The sheet and CSV read the same store.error_patterns as the screen,
so the numbers cannot disagree; markup is escaped on the sheet and
formula cells are escaped in the CSV. An empty store names no
errors instead of inventing counts.
"""

import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral"]


class ErrorsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.sara, _ = self.store.add_labeler("=Sara")
        self.omar, _ = self.store.add_labeler("<Omar>")
        lines = ["id,text"] + [f"t-{i},message {i}" for i in range(4)]
        result = parse_csv("\n".join(lines) + "\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "=err <batch>", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        self.store.assign_batch(batch_id, [self.sara["id"], self.omar["id"]], 4)
        answers = {
            (self.sara["id"], "t-0"): "neutral",
            (self.omar["id"], "t-0"): "negative",
            (self.sara["id"], "t-1"): "neutral",
            (self.omar["id"], "t-1"): "positive",
            (self.sara["id"], "t-2"): "positive",
            (self.omar["id"], "t-2"): "neutral",
            (self.sara["id"], "t-3"): "positive",
            (self.omar["id"], "t-3"): "positive",
        }
        for labeler in (self.sara, self.omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                self.store.submit(
                    assignment["id"],
                    [{"label": answers[(labeler["id"], assignment["external_id"])]}],
                )
        items = {i["external_id"]: i for i in self.store.list_items(batch_id)}
        self.store.adjudicate(
            items["t-0"]["id"], [{"label": "negative"}], "sarcasm", "QA lead"
        )
        self.store.adjudicate(
            items["t-1"]["id"], [{"label": "positive"}], "closing praise", "QA lead"
        )
        self.store.adjudicate(
            items["t-2"]["id"], [{"label": "positive"}], "closing praise", "QA lead"
        )

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_sheet_same_numbers_as_screen(self) -> None:
        result = self.store.error_patterns()
        self.assertEqual(result["total_errors"], 3)
        self.assertEqual(result["uncategorised"], 3)
        self.assertEqual(len(result["patterns"]), 3)
        self.assertEqual(sorted(p["count"] for p in result["patterns"]), [1, 1, 1])

        status, page = self.day.get("/errors")
        self.assertEqual(status, 200)
        self.assertIn('href="/errors/print"', page)
        self.assertIn('href="/errors.csv"', page)

        status, sheet = self.day.get("/errors/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable repeated errors", sheet)
        self.assertIn("3 of 3", sheet)
        self.assertIn("=Sara", sheet)
        self.assertIn("&lt;Omar&gt;", sheet)
        self.assertNotIn("<Omar>", sheet)
        self.assertIn("neutral → negative", sheet)
        self.assertIn("neutral → positive", sheet)
        self.assertIn("=err &lt;batch&gt;", sheet)
        self.assertNotIn("<batch>", sheet)
        self.assertIn("uncategorised", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by / date", sheet)
        self.assertIn("Reviewed by / date", sheet)

        status, csv_text = self.day.get("/errors.csv")
        self.assertEqual(status, 200)
        self.assertIn("'=Sara", csv_text)
        self.assertIn("neutral,negative", csv_text)
        self.assertIn("uncategorised", csv_text)

    def test_cause_recorded_on_screen_shows_on_sheet_and_csv(self) -> None:
        category = self.store.add_cause_category("guideline gap", "QA lead")
        self.store.set_pattern_cause(
            self.sara["id"], "neutral", "negative", None, category["id"], "QA lead"
        )
        result = self.store.error_patterns()
        self.assertEqual((result["uncategorised"], result["total_errors"]), (2, 3))
        status, sheet = self.day.get("/errors/print")
        self.assertEqual(status, 200)
        self.assertIn("2 of 3", sheet)
        self.assertIn("guideline gap", sheet)
        status, csv_text = self.day.get("/errors.csv")
        self.assertEqual(status, 200)
        self.assertIn("guideline gap", csv_text)

    def test_empty_store_names_no_errors(self) -> None:
        day = HttpDay()
        try:
            status, sheet = day.get("/errors/print")
            self.assertEqual(status, 200)
            self.assertIn("No errors against agreed/adjudicated finals yet.", sheet)
            self.assertIn("0 of 0", sheet)
            status, csv_text = day.get("/errors.csv")
            self.assertEqual(status, 200)
            self.assertIn("labeler", csv_text.splitlines()[0])
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
