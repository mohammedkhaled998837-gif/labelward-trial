"""Median pattern-cause decisions per named actor beside the register.

Worked example first: Alpha5098 records, clears, and records a
pattern cause (3 decisions), Beta5098 clears it (1), and
Gamma5098 records and clears it (2), so the named-actor counts
are 3, 1, and 2; sorted 1/2/3, the median is 2.00 beside
Decisions 6. Delta5098 then records, clears, records, and clears
(4), making the counts 3, 1, 2, and 4; sorted 1/2/3/4, the even
median is (2 + 3) / 2 = 2.50 beside Decisions 10. Before any
decision the median is undefined and the CSV is header only. A
decision with no recorded actor stays outside the median rather
than being invented as a named actor or a zero.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.importers import parse_csv
from labelward.pages.cause_decisions_print import (
    median_cause_decisions_per_actor,
)
from labelward.store_admin_types import EventRow
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def entry(actor: str | None) -> EventRow:
    return {
        "id": 1,
        "batch_id": None,
        "item_id": None,
        "kind": "pattern-cause-recorded",
        "actor": actor,
        "detail": "pattern",
        "created_at": "2026-12-30T00:00:00+00:00",
    }


class CauseMedianDecisionsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\nt-1,one\n", LABELS)
        assert not result["errors"], result["errors"]
        batch_id, _ = self.store.create_batch_from_import(
            "Cause median", "classification", LABELS, "csv", result
        )
        self.sara, _ = self.store.add_labeler("Sara5098")
        self.omar, _ = self.store.add_labeler("Omar5098")
        self.store.assign_batch(batch_id, [self.sara["id"], self.omar["id"]], 1)
        answers = {"Sara5098": "positive", "Omar5098": "negative"}
        for labeler in (self.sara, self.omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                self.store.submit(
                    assignment["id"], [{"label": answers[labeler["name"]]}]
                )
        item = self.store.list_items(batch_id)[0]
        self.store.adjudicate(
            item["id"], [{"label": "negative"}], "The text says no.", "Lead5098"
        )
        patterns = self.store.error_patterns()["patterns"]
        self.assertEqual(len(patterns), 1)
        self.category = self.store.add_cause_category("boundary missed", "Lead5098")

    def tearDown(self) -> None:
        self.day.close()

    def record(self, actor: str) -> None:
        self.store.set_pattern_cause(
            self.sara["id"],
            "positive",
            "negative",
            None,
            self.category["id"],
            actor,
        )

    def clear(self, actor: str) -> None:
        self.store.clear_pattern_cause(
            self.sara["id"], "positive", "negative", None, actor
        )

    def test_median_beside_register_counts_and_every_csv_row(self) -> None:
        status, empty = self.day.get("/errors/cause-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 0", empty)
        self.assertIn("Median pattern-cause decisions per actor: undefined", empty)
        status, empty_csv = self.day.get("/errors/cause-decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(
            list(csv.reader(io.StringIO(empty_csv))),
            [["decision", "detail", "by", "when", "median_cause_decisions_per_actor"]],
        )

        self.record("Alpha5098")
        self.clear("Alpha5098")
        self.record("Alpha5098")
        self.clear("Beta5098")
        self.record("Gamma5098")
        self.clear("Gamma5098")

        status, sheet = self.day.get("/errors/cause-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 6", sheet)
        self.assertIn("Median pattern-cause decisions per actor: 2.00", sheet)
        status, raw = self.day.get("/errors/cause-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            ["decision", "detail", "by", "when", "median_cause_decisions_per_actor"],
        )
        self.assertEqual(len(rows), 1 + 6)
        self.assertEqual([row[4] for row in rows[1:]], ["2.00"] * 6)

        self.record("Delta5098")
        self.clear("Delta5098")
        self.record("Delta5098")
        self.clear("Delta5098")

        status, sheet = self.day.get("/errors/cause-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 10", sheet)
        self.assertIn("Median pattern-cause decisions per actor: 2.50", sheet)
        status, raw = self.day.get("/errors/cause-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1 + 10)
        self.assertEqual([row[4] for row in rows[1:]], ["2.50"] * 10)

    def test_unrecorded_actor_outside_median(self) -> None:
        self.assertIsNone(median_cause_decisions_per_actor([]))
        self.assertIsNone(median_cause_decisions_per_actor([entry(None)]))
        self.assertIsNone(median_cause_decisions_per_actor([entry("  ")]))
        self.assertEqual(
            median_cause_decisions_per_actor(
                [entry("Alpha5098"), entry("Alpha5098"), entry(None)]
            ),
            Fraction(2),
        )


if __name__ == "__main__":
    unittest.main()
