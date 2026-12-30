"""Median project history entries per named actor beside the register.

Worked example first: Alpha5124 records three project history
entries, Gamma5124 records two, and Beta5124 records one, so the
named-actor counts are 3, 2, and 1; sorted 1/2/3, the median is
2.00 beside Entries 6. Delta5124 then records four, making the
counts 4, 3, 2, and 1; sorted 1/2/3/4, the even median is
(2 + 3) / 2 = 2.50 beside Entries 10. Before any entry the
median is undefined and the CSV is header only. An entry with no
recorded actor stays outside the median rather than being
invented as a named actor or a zero.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.pages.project_history_print import (
    median_project_history_entries_per_actor,
)
from labelward.store_projects_types import ProjectHistoryRow
from tests.http_helper import HttpDay


def entry(actor: str | None) -> ProjectHistoryRow:
    return {
        "id": 1,
        "project_id": 1,
        "batch_id": None,
        "action": "create",
        "old_value": None,
        "new_value": "Project5124",
        "reason": None,
        "actor": actor,
        "created_at": "2026-12-30T00:00:00+00:00",
    }


class ProjectHistoryMedianEntriesTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.project_number = 0

    def tearDown(self) -> None:
        self.day.close()

    def record(self, actor: str, count: int) -> None:
        for _ in range(count):
            self.project_number += 1
            self.store.create_project(f"Project5124-{self.project_number}", actor)

    def test_median_beside_register_and_csv(self) -> None:
        status, empty = self.day.get("/projects/history/print")
        self.assertEqual(status, 200)
        self.assertIn("Median project history entries per actor: undefined", empty)
        status, empty_csv = self.day.get("/projects/history.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(empty_csv)))
        self.assertEqual(
            rows,
            [
                [
                    "id",
                    "project_id",
                    "batch_id",
                    "action",
                    "old_value",
                    "new_value",
                    "actor",
                    "reason",
                    "created_at",
                    "median_project_history_entries_per_actor",
                ]
            ],
        )

        self.record("Alpha5124", 3)
        self.record("Gamma5124", 2)
        self.record("Beta5124", 1)
        status, sheet = self.day.get("/projects/history/print")
        self.assertEqual(status, 200)
        self.assertIn("Entries 6", sheet)
        self.assertIn("Median project history entries per actor: 2.00", sheet)
        status, text = self.day.get("/projects/history.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 7)
        self.assertEqual([r[9] for r in rows[1:]], ["2.00"] * 6)

        self.record("Delta5124", 4)
        status, sheet = self.day.get("/projects/history/print")
        self.assertEqual(status, 200)
        self.assertIn("Entries 10", sheet)
        self.assertIn("Median project history entries per actor: 2.50", sheet)
        status, text = self.day.get("/projects/history.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 11)
        self.assertEqual([r[9] for r in rows[1:]], ["2.50"] * 10)

    def test_unrecorded_actor_outside_median(self) -> None:
        self.assertIsNone(median_project_history_entries_per_actor([]))
        self.assertIsNone(median_project_history_entries_per_actor([entry(None)]))
        self.assertIsNone(median_project_history_entries_per_actor([entry("  ")]))
        self.assertEqual(
            median_project_history_entries_per_actor(
                [entry("Alpha5124"), entry("Alpha5124"), entry(None)]
            ),
            Fraction(2),
        )


if __name__ == "__main__":
    unittest.main()
