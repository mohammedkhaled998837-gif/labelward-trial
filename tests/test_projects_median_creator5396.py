"""Median active projects per creator on the Projects screen.

Hand-calculated first: Lead5396 created 3 active projects,
Dana5396 created 1 and Mona5396 created 2, while a withdrawn
project by Karl5396 and a merged project by Lead5396 stay
outside. Counts per creator sorted 1/2/3 give median 2.00
beside Active 6, on the screen, the printed sheet and every
CSV row. Adding 4 active projects by Karl5396 makes the
counts 1/2/3/4, median (2+3)/2 = 2.50 beside Active 10. With
no active project the median is undefined, never zero, and
the CSV is header only with the new column last. Each named
creator of an active project is weighted equally; a creator
with no active project is not invented as a zero. The median
is the middle count, or the mean of the two middle counts for
an even creator count (NIST/SEMATECH e-Handbook 1.3.5.1); no
typical project count is imposed.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.pages.projects import median_active_projects_per_creator
from labelward.store_projects_types import ProjectRow
from tests.http_helper import HttpDay


def project(name: str, creator: str, withdrawn: bool = False) -> ProjectRow:
    return {
        "id": abs(hash(name)) % 100000,
        "name": name,
        "created_by": creator,
        "created_at": "2027-01-01",
        "merged_into_id": None,
        "withdrawn_at": "2027-01-02" if withdrawn else None,
        "withdraw_reason": "left" if withdrawn else None,
        "batch_count": 0,
        "merged_into_name": None,
    }


class ProjectsMedianCreator5396Test(unittest.TestCase):
    def test_unit_counts(self) -> None:
        rows = (
            [project(f"A{i}", "Lead") for i in range(3)]
            + [project("B0", "Dana")]
            + [project(f"C{i}", "Mona") for i in range(2)]
            + [project("W0", "Karl", withdrawn=True)]
        )
        self.assertEqual(median_active_projects_per_creator(rows), Fraction(2))
        rows += [project(f"D{i}", "Karl") for i in range(4)]
        self.assertEqual(median_active_projects_per_creator(rows), Fraction(5, 2))
        self.assertIsNone(median_active_projects_per_creator([]))
        self.assertIsNone(
            median_active_projects_per_creator([project("W1", "Karl", withdrawn=True)])
        )

    def test_screen_print_csv_median(self) -> None:
        day = HttpDay()
        try:
            store = day.store
            lead = None
            for index in range(3):
                lead = store.create_project(f"LeadP{index}", "Lead5396")
            store.create_project("DanaP0", "Dana5396")
            for index in range(2):
                store.create_project(f"MonaP{index}", "Mona5396")
            withdrawn = store.create_project("KarlW0", "Karl5396")
            store.withdraw_project(withdrawn["id"], "Karl5396", "left")
            merged = store.create_project("LeadM0", "Lead5396")
            assert lead is not None
            store.merge_projects(merged["id"], lead["id"], "Lead5396", "same")

            status, page = day.get("/projects")
            self.assertEqual(status, 200)
            self.assertIn("Median active projects per creator 2.00", page)
            status, sheet = day.get("/projects/print")
            self.assertEqual(status, 200)
            self.assertIn("Active 6", sheet)
            self.assertIn("Median active projects per creator 2.00", sheet)
            status, raw = day.get("/projects.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(rows[0][-1], "median_active_projects_per_creator")
            self.assertEqual(len(rows), 1 + 8)
            self.assertEqual({row[-1] for row in rows[1:]}, {"2.00"})

            for index in range(4):
                store.create_project(f"KarlP{index}", "Karl5396")
            status, sheet = day.get("/projects/print")
            self.assertEqual(status, 200)
            self.assertIn("Active 10", sheet)
            self.assertIn("Median active projects per creator 2.50", sheet)
            status, raw = day.get("/projects.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual({row[-1] for row in rows[1:]}, {"2.50"})
        finally:
            day.close()

    def test_no_active_project_undefined(self) -> None:
        day = HttpDay()
        try:
            status, page = day.get("/projects")
            self.assertEqual(status, 200)
            self.assertIn("Median active projects per creator undefined", page)
            status, raw = day.get("/projects.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(len(rows), 1)
            self.assertEqual(len(rows[0]), 7)
            self.assertEqual(rows[0][-1], "median_active_projects_per_creator")
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
