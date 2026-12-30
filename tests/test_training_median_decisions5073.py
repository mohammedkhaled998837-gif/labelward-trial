"""Median training decisions per named actor beside the register.

Worked example first: Alpha5073 creates three training sessions,
Beta5073 creates one, and Gamma5073 creates two, so the
named-actor counts are 3, 1, and 2; sorted 1/2/3, the median is
2.00 beside Decisions 6. Delta5073 then creates four, making the
counts 3, 1, 2, and 4; sorted 1/2/3/4, the even median is
(2 + 3) / 2 = 2.50 beside Decisions 10. Before any decision the
median is undefined and the CSV is header only. A decision with
no recorded actor stays outside the median rather than being
invented as a named actor or a zero.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.pages.training_decisions_print import (
    median_training_decisions_per_actor,
)
from labelward.store_admin_types import EventRow
from tests.http_helper import HttpDay
from tests.test_after_report import build


def entry(actor: str | None) -> EventRow:
    return {
        "id": 1,
        "batch_id": None,
        "item_id": None,
        "kind": "training-created",
        "actor": actor,
        "detail": "session",
        "created_at": "2026-12-30T00:00:00+00:00",
    }


class TrainingMedianDecisionsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        ctx = build(self.store)
        self.labeler_id = ctx["omar"]["id"]

    def tearDown(self) -> None:
        self.day.close()

    def create(self, actor: str, count: int) -> None:
        for index in range(count):
            self.store.create_training_session(
                self.labeler_id,
                f"Drill {actor} {index}",
                "bar",
                50,
                actor,
            )

    def test_median_beside_register_counts_and_every_csv_row(self) -> None:
        status, empty = self.day.get("/training/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 0", empty)
        self.assertIn("Median training decisions per actor: undefined", empty)
        status, empty_csv = self.day.get("/training/decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(
            list(csv.reader(io.StringIO(empty_csv))),
            [["action", "detail", "by", "when", "median_training_decisions_per_actor"]],
        )

        self.create("Alpha5073", 3)
        self.create("Beta5073", 1)
        self.create("Gamma5073", 2)

        status, sheet = self.day.get("/training/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 6", sheet)
        self.assertIn("Median training decisions per actor: 2.00", sheet)
        status, raw = self.day.get("/training/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            ["action", "detail", "by", "when", "median_training_decisions_per_actor"],
        )
        self.assertEqual(len(rows), 1 + 6)
        self.assertEqual([row[4] for row in rows[1:]], ["2.00"] * 6)

        self.create("Delta5073", 4)

        status, sheet = self.day.get("/training/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 10", sheet)
        self.assertIn("Median training decisions per actor: 2.50", sheet)
        status, raw = self.day.get("/training/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1 + 10)
        self.assertEqual([row[4] for row in rows[1:]], ["2.50"] * 10)

    def test_unrecorded_actor_outside_median(self) -> None:
        self.assertIsNone(median_training_decisions_per_actor([]))
        self.assertIsNone(median_training_decisions_per_actor([entry(None)]))
        self.assertIsNone(median_training_decisions_per_actor([entry("  ")]))
        self.assertEqual(
            median_training_decisions_per_actor(
                [entry("Alpha5073"), entry("Alpha5073"), entry(None)]
            ),
            Fraction(2),
        )


if __name__ == "__main__":
    unittest.main()
