"""Median imported tasks per named project in the month split.

Hand-calculated first: in the chosen period Alpha5365 imported
3 tasks, Beta5365 imported 1 and Gamma5365 imported 2, while
5 further tasks carry no project and sit in Unassigned, outside
the median, and Total imported is 11. Sorted named-project
counts 1/2/3, so the median is 2.00 beside Projects 4 (the
three named projects plus Unassigned) on the printable month
project sheet and every CSV row. Adding Delta5365 with
4 imported tasks makes the named counts 1/2/3/4, so the even
median is (2+3)/2 = 2.50 beside Projects 5. A period with no
named project is undefined, never 0, and its Unassigned and
Total CSV rows carry undefined in the new last column.
"""

import csv
import io
import unittest
from fractions import Fraction
from typing import cast

from labelward.importers import parse_csv
from labelward.pages.month_projects_print import (
    median_month_imported_per_project,
)
from labelward.store import Store
from labelward.store_periods_split import SplitRow
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]
PERIOD = "start=2000-01-01&end=2100-01-01"


def split_row5365(project: str, imported: int) -> SplitRow:
    return cast(SplitRow, {"project": project, "imported": imported})


def import5365(store: Store, name: str, tasks: int, answer: str) -> None:
    text = "id,text\n" + "".join(f"{name}-{n},task {n}\n" for n in range(1, tasks + 1))
    result = parse_csv(text, LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name,
        "classification",
        LABELS,
        "csv",
        result,
        project_answer=answer,
        project_actor="Lead5365",
    )
    assert batch_id is not None


class MonthProjectsMedianImported5365Test(unittest.TestCase):
    def test_median_imported_per_named_project(self) -> None:
        day = HttpDay()
        try:
            store = day.store
            for name, tasks in (
                ("Alpha5365", 3),
                ("Beta5365", 1),
                ("Gamma5365", 2),
            ):
                project = store.create_project(name, "Lead5365")
                import5365(store, f"{name} batch", tasks, f"existing:{project['id']}")
            import5365(store, "Plain5365 batch", 5, "none")

            status, sheet = day.get(f"/month/projects/print?{PERIOD}")
            self.assertEqual(status, 200)
            self.assertIn("Projects 4", sheet)
            self.assertIn("Median imported tasks per named project: 2.00", sheet)
            status, raw = day.get(f"/month/projects.csv?{PERIOD}")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(rows[0][-1], "median_month_imported_per_project")
            self.assertEqual(len(rows), 6)
            for row in rows[1:]:
                self.assertEqual(row[-1], "2.00", row)
            by_project = {row[2]: row for row in rows[1:]}
            self.assertEqual(by_project["Unassigned"][3], "5")
            self.assertEqual(by_project["Total"][3], "11")

            delta = store.create_project("Delta5365", "Lead5365")
            import5365(store, "Delta5365 batch", 4, f"existing:{delta['id']}")
            status, sheet = day.get(f"/month/projects/print?{PERIOD}")
            self.assertEqual(status, 200)
            self.assertIn("Projects 5", sheet)
            self.assertIn("Median imported tasks per named project: 2.50", sheet)
            status, raw = day.get(f"/month/projects.csv?{PERIOD}")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(len(rows), 7)
            for row in rows[1:]:
                self.assertEqual(row[-1], "2.50", row)

            empty = "start=1990-01-01&end=1990-12-31"
            status, sheet = day.get(f"/month/projects/print?{empty}")
            self.assertEqual(status, 200)
            self.assertIn("Median imported tasks per named project: undefined", sheet)
            status, raw = day.get(f"/month/projects.csv?{empty}")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(rows[0][-1], "median_month_imported_per_project")
            self.assertEqual(len(rows), 3)
            for row in rows[1:]:
                self.assertEqual(row[-1], "undefined", row)
        finally:
            day.close()

    def test_median_unit_counts(self) -> None:
        rows = [
            split_row5365("A5365", 7),
            split_row5365("B5365", 1),
            split_row5365("C5365", 7),
            split_row5365("D5365", 12),
            split_row5365("Unassigned", 100),
            split_row5365("Total", 127),
        ]
        self.assertEqual(median_month_imported_per_project(rows), Fraction(7))
        self.assertEqual(
            median_month_imported_per_project(
                [
                    split_row5365("A5365", 2),
                    split_row5365("B5365", 9),
                    split_row5365("C5365", 4),
                ]
            ),
            Fraction(4),
        )
        self.assertEqual(
            median_month_imported_per_project(
                [split_row5365("A5365", 3), split_row5365("B5365", 4)]
            ),
            Fraction(7, 2),
        )
        self.assertEqual(
            median_month_imported_per_project([split_row5365("A5365", 5)]),
            Fraction(5),
        )
        self.assertIsNone(median_month_imported_per_project([]))
        self.assertIsNone(
            median_month_imported_per_project(
                [split_row5365("Unassigned", 0), split_row5365("Total", 0)]
            )
        )


if __name__ == "__main__":
    unittest.main()
