"""Printable cause-category register.

Hand-calculated first: Sara and Omar double-label 2 tasks.
t-0 Sara neutral, Omar negative -> adjudicated negative:
    Sara error neutral -> negative (1 pattern, 1 error).
t-1 Sara neutral, Omar positive -> adjudicated positive:
    Sara error neutral -> positive (1 pattern, 1 error).
Categories named by the lead: "=Sarcasm <3726>" by
"=Lead <3726>" and "Unused3726" by "Lead3726". Recording the
first category on Sara neutral -> negative makes categories 2 =
in use 1 + not used yet 1, categorised errors 1; the used
category carries patterns 1 and errors 1, the unused one 0 and
0 named "not used yet". Markup escaped on the sheet, CSV
formula cells escaped. An empty register names categories 0
and its CSV is the header only.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral"]


class CauseCategoriesPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def test_empty_register_named(self) -> None:
        status, sheet = self.day.get("/errors/categories/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable cause categories", sheet)
        self.assertIn("Categories 0", sheet)
        self.assertIn("No cause categories yet", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        status, raw = self.day.get("/errors/categories.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1)

    def test_categories_print_and_csv(self) -> None:
        sara, _ = self.store.add_labeler("Sara3726")
        omar, _ = self.store.add_labeler("Omar3726")
        result = parse_csv("id,text\nt-0,first\nt-1,second\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "batch3726", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.store.assign_batch(batch_id, [sara["id"], omar["id"]], 2)
        answers = {
            (sara["id"], "t-0"): "neutral",
            (omar["id"], "t-0"): "negative",
            (sara["id"], "t-1"): "neutral",
            (omar["id"], "t-1"): "positive",
        }
        for labeler in (sara, omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                self.store.submit(
                    assignment["id"],
                    [{"label": answers[(labeler["id"], assignment["external_id"])]}],
                )
        items = {i["external_id"]: i for i in self.store.list_items(batch_id)}
        self.store.adjudicate(
            items["t-0"]["id"], [{"label": "negative"}], "sarcasm", "Lead3726"
        )
        self.store.adjudicate(
            items["t-1"]["id"], [{"label": "positive"}], "praise", "Lead3726"
        )
        used = self.store.add_cause_category("=Sarcasm <3726>", "=Lead <3726>")
        unused = self.store.add_cause_category("Unused3726", "Lead3726")
        self.store.set_pattern_cause(
            sara["id"], "neutral", "negative", None, used["id"], "Lead3726"
        )

        # Screen first: both categories listed, sheet/CSV linked.
        status, page = self.day.get("/errors")
        self.assertEqual(status, 200)
        self.assertIn("=Sarcasm &lt;3726&gt;", page)
        self.assertIn("Unused3726", page)
        self.assertIn("/errors/categories/print", page)
        self.assertIn("/errors/categories.csv", page)

        status, sheet = self.day.get("/errors/categories/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable cause categories", sheet)
        self.assertIn("Categories 2", sheet)
        self.assertIn("In use 1", sheet)
        self.assertIn("Not used yet 1", sheet)
        self.assertIn("Categorised errors 1", sheet)
        self.assertIn("=Sarcasm &lt;3726&gt;", sheet)
        self.assertIn("=Lead &lt;3726&gt;", sheet)
        self.assertIn("Unused3726", sheet)
        self.assertIn("not used yet", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)

        status, raw = self.day.get("/errors/categories.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 3)
        by_id = {r[0]: r for r in rows[1:]}
        self.assertIn("'=Sarcasm <3726>", by_id[str(used["id"])])
        self.assertIn("'=Lead <3726>", by_id[str(used["id"])])
        self.assertIn("in use", by_id[str(used["id"])])
        self.assertIn("not used yet", by_id[str(unused["id"])])


if __name__ == "__main__":
    unittest.main()
