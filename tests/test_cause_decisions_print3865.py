"""Printable pattern-cause decisions register sheet and CSV.

Hand-calculated first: Sara3865 chose positive, Omar3865 chose
negative, final adjudicated negative, so one error pattern
(positive -> negative) exists for Sara3865. Record its cause by
"=Lead <3865>", clear it by Mona3865, record it again by
Omar3865. The register carries decisions 3 = recorded 2 +
cleared 1, newest first: Omar3865's record before Mona3865's
clear before =Lead <3865>'s record, each detail naming the
pattern as recorded. Before any decision the register is 0
named empty, CSV header only. Both read the same
pattern-cause-recorded / pattern-cause-cleared events the store
writes; the Repeated errors sheet shows the standing cause only.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class CauseDecisionsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\nt-1,one\n", LABELS)
        assert not result["errors"], result["errors"]
        batch_id, _ = self.store.create_batch_from_import(
            "Cause decisions", "classification", LABELS, "csv", result
        )
        self.sara, _ = self.store.add_labeler("Sara3865")
        self.omar, _ = self.store.add_labeler("Omar3865")
        self.store.assign_batch(batch_id, [self.sara["id"], self.omar["id"]], 1)
        answers = {"Sara3865": "positive", "Omar3865": "negative"}
        for labeler in (self.sara, self.omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                self.store.submit(
                    assignment["id"], [{"label": answers[labeler["name"]]}]
                )
        item = self.store.list_items(batch_id)[0]
        self.store.adjudicate(
            item["id"], [{"label": "negative"}], "The text says no.", "Lead3865"
        )
        patterns = self.store.error_patterns()["patterns"]
        self.assertEqual(len(patterns), 1)
        self.assertEqual(patterns[0]["labeler_name"], "Sara3865")
        self.category = self.store.add_cause_category("boundary missed", "Lead3865")

    def tearDown(self) -> None:
        self.day.close()

    def decide(self) -> None:
        self.store.set_pattern_cause(
            self.sara["id"],
            "positive",
            "negative",
            None,
            self.category["id"],
            "=Lead <3865>",
        )
        self.store.clear_pattern_cause(
            self.sara["id"], "positive", "negative", None, "Mona3865"
        )
        self.store.set_pattern_cause(
            self.sara["id"],
            "positive",
            "negative",
            None,
            self.category["id"],
            "Omar3865",
        )

    def test_printable_register_newest_first(self) -> None:
        status, empty = self.day.get("/errors/cause-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable pattern-cause decisions", empty)
        self.assertIn("Decisions 0", empty)
        self.assertNotIn("<form", empty)
        status, empty_csv = self.day.get("/errors/cause-decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(empty_csv.strip().splitlines()), 1)

        self.decide()
        status, screen = self.day.get("/errors")
        self.assertEqual(status, 200)
        self.assertIn("/errors/cause-decisions/print", screen)
        self.assertIn("/errors/cause-decisions.csv", screen)

        status, sheet = self.day.get("/errors/cause-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 3", sheet)
        self.assertIn("recorded 2", sheet)
        self.assertIn("cleared 1", sheet)
        self.assertLess(sheet.index("Omar3865"), sheet.index("Mona3865"))
        self.assertLess(sheet.index("Mona3865"), sheet.index("=Lead &lt;3865&gt;"))
        self.assertNotIn("=Lead <3865>", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by", sheet)

        status, text = self.day.get("/errors/cause-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(
            rows[0],
            ["decision", "detail", "by", "when", "median_cause_decisions_per_actor"],
        )
        self.assertEqual([r[4] for r in rows[1:]], ["1.00"] * 3)
        self.assertEqual(len(rows), 4)
        self.assertEqual([r[0] for r in rows[1:]], ["recorded", "cleared", "recorded"])
        self.assertEqual(
            [r[2] for r in rows[1:]], ["Omar3865", "Mona3865", "'=Lead <3865>"]
        )
        for row in rows[1:]:
            self.assertIn("positive -> negative", row[1])


if __name__ == "__main__":
    unittest.main()
