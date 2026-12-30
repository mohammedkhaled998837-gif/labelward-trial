"""Median quiz decisions per named actor beside the register.

Worked example first: Alpha5084 creates three quizzes, Gamma5084
creates two, and Beta5084 creates one, so the named-actor counts
are 3, 2, and 1; sorted 1/2/3, the median is 2.00 beside
Decisions 6. Delta5084 then creates four, making the counts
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

from labelward.pages.quiz_decisions_print import (
    median_quiz_decisions_per_actor,
)
from labelward.store_admin_types import EventRow
from tests.http_helper import HttpDay


def entry(actor: str | None) -> EventRow:
    return {
        "id": 1,
        "batch_id": None,
        "item_id": None,
        "kind": "quiz_created",
        "actor": actor,
        "detail": "quiz",
        "created_at": "2026-12-30T00:00:00+00:00",
    }


class QuizMedianDecisionsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def create(self, actor: str, count: int) -> None:
        for index in range(count):
            self.store.create_quiz(f"{actor} quiz {index}", "50", created_by=actor)

    def test_median_beside_register_and_csv(self) -> None:
        status, empty = self.day.get("/quiz/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Median quiz decisions per actor: undefined", empty)
        status, empty_csv = self.day.get("/quiz/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(empty_csv)))
        self.assertEqual(
            rows,
            [["decision", "detail", "by", "when", "median_quiz_decisions_per_actor"]],
        )

        self.create("Alpha5084", 3)
        self.create("Gamma5084", 2)
        self.create("Beta5084", 1)
        status, sheet = self.day.get("/quiz/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 6", sheet)
        self.assertIn("Median quiz decisions per actor: 2.00", sheet)
        status, text = self.day.get("/quiz/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 7)
        self.assertEqual([r[4] for r in rows[1:]], ["2.00"] * 6)

        self.create("Delta5084", 4)
        status, sheet = self.day.get("/quiz/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 10", sheet)
        self.assertIn("Median quiz decisions per actor: 2.50", sheet)
        status, text = self.day.get("/quiz/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 11)
        self.assertEqual([r[4] for r in rows[1:]], ["2.50"] * 10)

    def test_unnamed_actor_stays_outside(self) -> None:
        self.assertIsNone(median_quiz_decisions_per_actor([]))
        self.assertIsNone(median_quiz_decisions_per_actor([entry(None)]))
        self.assertIsNone(median_quiz_decisions_per_actor([entry("  ")]))
        self.assertEqual(
            median_quiz_decisions_per_actor(
                [entry("Alpha5084"), entry("Alpha5084"), entry(None)]
            ),
            Fraction(2),
        )


if __name__ == "__main__":
    unittest.main()
