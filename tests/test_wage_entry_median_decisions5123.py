"""Median wage entry decisions per named actor beside the register.

Worked example first: Alpha5123 adds three entries, Gamma5123
adds two, and Beta5123 adds one, so the named-actor counts are
3, 2, and 1; sorted 1/2/3, the median is 2.00 beside
Decisions 6. Delta5123 then adds four, making the counts
4, 3, 2, and 1; sorted 1/2/3/4, the even median is
(2 + 3) / 2 = 2.50 beside Decisions 10. Before any decision the
median is undefined and the CSV is header only. A decision with
no recorded actor stays outside the median rather than being
invented as a named actor or a zero.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.pages.wage_entry_decisions_print import (
    median_wage_entry_decisions_per_actor,
)
from labelward.store_admin_types import EventRow
from tests.http_helper import HttpDay


def entry(actor: str | None) -> EventRow:
    return {
        "id": 1,
        "batch_id": None,
        "item_id": None,
        "kind": "wage_entry_added",
        "actor": actor,
        "detail": "entry",
        "created_at": "2026-12-30T00:00:00+00:00",
    }


class WageEntryMedianDecisionsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.statement_id = self.store.create_wage_statement(
            "2027-01-04", "2027-01-10", "EGP", "2", created_by="QA lead"
        )
        self.serial = 0

    def tearDown(self) -> None:
        self.day.close()

    def add(self, actor: str, count: int) -> None:
        for _ in range(count):
            self.serial += 1
            labeler, _ = self.store.add_labeler(f"Worker5123-{self.serial}")
            self.store.add_wage_entry(
                self.statement_id,
                labeler["id"],
                "10",
                "40",
                recorded_by=actor,
            )

    def test_median_beside_register_and_csv(self) -> None:
        status, empty = self.day.get("/wages/entry-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Median wage entry decisions per actor: undefined", empty)
        status, empty_csv = self.day.get("/wages/entry-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(empty_csv)))
        self.assertEqual(
            rows,
            [
                [
                    "decision",
                    "detail",
                    "by",
                    "when",
                    "median_wage_entry_decisions_per_actor",
                ]
            ],
        )

        self.add("Alpha5123", 3)
        self.add("Gamma5123", 2)
        self.add("Beta5123", 1)
        status, sheet = self.day.get("/wages/entry-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 6", sheet)
        self.assertIn("Median wage entry decisions per actor: 2.00", sheet)
        status, text = self.day.get("/wages/entry-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 7)
        self.assertEqual([r[4] for r in rows[1:]], ["2.00"] * 6)

        self.add("Delta5123", 4)
        status, sheet = self.day.get("/wages/entry-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 10", sheet)
        self.assertIn("Median wage entry decisions per actor: 2.50", sheet)
        status, text = self.day.get("/wages/entry-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 11)
        self.assertEqual([r[4] for r in rows[1:]], ["2.50"] * 10)

    def test_unrecorded_actor_outside_median(self) -> None:
        self.assertIsNone(median_wage_entry_decisions_per_actor([]))
        self.assertIsNone(median_wage_entry_decisions_per_actor([entry(None)]))
        self.assertIsNone(median_wage_entry_decisions_per_actor([entry("  ")]))
        self.assertEqual(
            median_wage_entry_decisions_per_actor(
                [entry("Alpha5123"), entry("Alpha5123"), entry(None)]
            ),
            Fraction(2),
        )


if __name__ == "__main__":
    unittest.main()
