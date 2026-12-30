"""Median wage statement decisions per named actor beside the register.

Worked example first: Alpha5107 creates three statements, Gamma5107
creates two, and Beta5107 creates one, so the named-actor counts
are 3, 2, and 1; sorted 1/2/3, the median is 2.00 beside
Decisions 6. Delta5107 then creates four, making the counts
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

from labelward.pages.wage_statement_decisions_print import (
    median_wage_statement_decisions_per_actor,
)
from labelward.store_admin_types import EventRow
from tests.http_helper import HttpDay


def entry(actor: str | None) -> EventRow:
    return {
        "id": 1,
        "batch_id": None,
        "item_id": None,
        "kind": "wage_statement_created",
        "actor": actor,
        "detail": "statement",
        "created_at": "2026-12-30T00:00:00+00:00",
    }


class WageStatementMedianDecisionsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def create(self, actor: str, count: int) -> None:
        for index in range(count):
            self.store.create_wage_statement(
                f"2027-0{index + 1}-04",
                f"2027-0{index + 1}-10",
                "EGP",
                "2",
                created_by=actor,
            )

    def test_median_beside_register_and_csv(self) -> None:
        status, empty = self.day.get("/wages/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Median wage statement decisions per actor: undefined", empty)
        status, empty_csv = self.day.get("/wages/decisions.csv")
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
                    "median_wage_statement_decisions_per_actor",
                ]
            ],
        )

        self.create("Alpha5107", 3)
        self.create("Gamma5107", 2)
        self.create("Beta5107", 1)
        status, sheet = self.day.get("/wages/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 6", sheet)
        self.assertIn("Median wage statement decisions per actor: 2.00", sheet)
        status, text = self.day.get("/wages/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 7)
        self.assertEqual([r[4] for r in rows[1:]], ["2.00"] * 6)

        self.create("Delta5107", 4)
        status, sheet = self.day.get("/wages/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 10", sheet)
        self.assertIn("Median wage statement decisions per actor: 2.50", sheet)
        status, text = self.day.get("/wages/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 11)
        self.assertEqual([r[4] for r in rows[1:]], ["2.50"] * 10)

    def test_unrecorded_actor_outside_median(self) -> None:
        self.assertIsNone(median_wage_statement_decisions_per_actor([]))
        self.assertIsNone(median_wage_statement_decisions_per_actor([entry(None)]))
        self.assertIsNone(median_wage_statement_decisions_per_actor([entry("  ")]))
        self.assertEqual(
            median_wage_statement_decisions_per_actor(
                [entry("Alpha5107"), entry("Alpha5107"), entry(None)]
            ),
            Fraction(2),
        )


if __name__ == "__main__":
    unittest.main()
