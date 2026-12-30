"""Median batches per active project on the Projects screen.

Hand-calculated first: active projects hold 3, 1, 0, and 2 batches,
sorted 0, 1, 2, 3, so the median is (1 + 2) / 2 = 1.50 batches
beside 6 batches counted. A merged project and a withdrawn project
hold no batches and stay out of the median, so it stays 1.50.
With no active project the median is undefined, never 0; active
projects holding no batches give a true 0.00.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def add_batch(day: HttpDay, name: str, project_id: int) -> None:
    result = parse_csv(f"id,text\n{name},message\n", LABELS)
    assert not result["errors"]
    batch_id, _ = day.store.create_batch_from_import(
        name,
        "classification",
        LABELS,
        "csv",
        result,
        project_answer=f"existing:{project_id}",
        project_actor="QA lead",
    )
    assert isinstance(batch_id, int)


class ProjectsMedianBatchesTest(unittest.TestCase):
    def test_median_batches_per_active_project(self) -> None:
        day = HttpDay()
        try:
            store = day.store
            alpha = store.create_project("Alpha4852", "QA lead")
            beta = store.create_project("Beta4852", "QA lead")
            store.create_project("Gamma4852", "QA lead")
            delta = store.create_project("Delta4852", "QA lead")
            for index in range(3):
                add_batch(day, f"A{index}", alpha["id"])
            add_batch(day, "B0", beta["id"])
            for index in range(2):
                add_batch(day, f"D{index}", delta["id"])
            merged = store.create_project("Merged4852", "QA lead")
            store.merge_projects(merged["id"], alpha["id"], "QA lead", "same client")
            withdrawn = store.create_project("Withdrawn4852", "QA lead")
            store.withdraw_project(withdrawn["id"], "QA lead", "client left")
            counts = {
                p["name"]: p["batch_count"]
                for p in store.list_projects()
                if not p["merged_into_id"] and not p["withdrawn_at"]
            }
            self.assertEqual(
                counts,
                {
                    "Alpha4852": 3,
                    "Beta4852": 1,
                    "Gamma4852": 0,
                    "Delta4852": 2,
                },
            )
            status, page = day.get("/projects")
            self.assertEqual(status, 200)
            self.assertIn("Median batches per active project 1.50", page)
            status, sheet = day.get("/projects/print")
            self.assertEqual(status, 200)
            self.assertIn("Batches counted 6", sheet)
            self.assertIn("Median batches per active project 1.50", sheet)
            status, raw = day.get("/projects.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(
                rows[0],
                [
                    "project",
                    "state",
                    "batches",
                    "detail",
                    "median_batches_per_active_project",
                    "median_history_entries_per_active_project",
                    "median_active_projects_per_creator",
                ],
            )
            self.assertEqual(len(rows), 7)
            for row in rows[1:]:
                self.assertEqual(row[4], "1.50")
                self.assertEqual(row[6], "4.00")
        finally:
            day.close()

    def test_no_active_project_median_undefined(self) -> None:
        day = HttpDay()
        try:
            status, page = day.get("/projects")
            self.assertEqual(status, 200)
            self.assertIn("Median batches per active project undefined", page)
            status, sheet = day.get("/projects/print")
            self.assertEqual(status, 200)
            self.assertIn("Median batches per active project undefined", sheet)
            status, raw = day.get("/projects.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(rows[0][-3], "median_batches_per_active_project")
            self.assertEqual(len(rows), 1)
        finally:
            day.close()

    def test_active_projects_without_batches_true_zero(self) -> None:
        day = HttpDay()
        try:
            day.store.create_project("Empty4852", "QA lead")
            status, page = day.get("/projects")
            self.assertEqual(status, 200)
            self.assertIn("Median batches per active project 0.00", page)
            status, raw = day.get("/projects.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(rows[1][4], "0.00")
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
