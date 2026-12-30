"""Median cause-category changes per named actor beside the register.

Worked example first: Alpha5119 renames a category three times,
Gamma5119 renames it twice, and Beta5119 renames it once, so the
named-actor counts are 3, 2, and 1; sorted 1/2/3, the median is
2.00 beside Changes 6. Delta5119 then renames it four times,
making the counts 4, 3, 2, and 1; sorted 1/2/3/4, the even
median is (2 + 3) / 2 = 2.50 beside Changes 10. Before any
change the median is undefined and the CSV is header only. A
change with no recorded actor stays outside the median rather
than being invented as a named actor or a zero.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.pages.cause_category_changes_print import (
    median_cause_category_changes_per_actor,
)
from labelward.store_admin_types import EventRow
from tests.http_helper import HttpDay


def entry(actor: str | None) -> EventRow:
    return {
        "id": 1,
        "batch_id": None,
        "item_id": None,
        "kind": "cause-category-renamed",
        "actor": actor,
        "detail": "category",
        "created_at": "2026-12-30T00:00:00+00:00",
    }


class CauseCategoryMedianChangesTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.category = self.store.add_cause_category("category5119-00", "Lead5119")
        self.next_name = 0

    def tearDown(self) -> None:
        self.day.close()

    def rename(self, actor: str, count: int) -> None:
        for _ in range(count):
            self.next_name += 1
            self.store.rename_cause_category(
                self.category["id"],
                f"category5119-{self.next_name:02d}",
                actor,
            )

    def test_median_beside_register_and_csv(self) -> None:
        status, empty = self.day.get("/errors/category-changes/print")
        self.assertEqual(status, 200)
        self.assertIn("Median cause-category changes per actor: undefined", empty)
        status, empty_csv = self.day.get("/errors/category-changes.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(empty_csv)))
        self.assertEqual(
            rows,
            [
                [
                    "change",
                    "detail",
                    "by",
                    "when",
                    "median_cause_category_changes_per_actor",
                ]
            ],
        )

        self.rename("Alpha5119", 3)
        self.rename("Gamma5119", 2)
        self.rename("Beta5119", 1)
        status, sheet = self.day.get("/errors/category-changes/print")
        self.assertEqual(status, 200)
        self.assertIn("Changes 6", sheet)
        self.assertIn("Median cause-category changes per actor: 2.00", sheet)
        status, text = self.day.get("/errors/category-changes.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 7)
        self.assertEqual([r[4] for r in rows[1:]], ["2.00"] * 6)

        self.rename("Delta5119", 4)
        status, sheet = self.day.get("/errors/category-changes/print")
        self.assertEqual(status, 200)
        self.assertIn("Changes 10", sheet)
        self.assertIn("Median cause-category changes per actor: 2.50", sheet)
        status, text = self.day.get("/errors/category-changes.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 11)
        self.assertEqual([r[4] for r in rows[1:]], ["2.50"] * 10)

    def test_unrecorded_actor_outside_median(self) -> None:
        self.assertIsNone(median_cause_category_changes_per_actor([]))
        self.assertIsNone(median_cause_category_changes_per_actor([entry(None)]))
        self.assertIsNone(median_cause_category_changes_per_actor([entry("  ")]))
        self.assertEqual(
            median_cause_category_changes_per_actor(
                [entry("Alpha5119"), entry("Alpha5119"), entry(None)]
            ),
            Fraction(2),
        )


if __name__ == "__main__":
    unittest.main()
