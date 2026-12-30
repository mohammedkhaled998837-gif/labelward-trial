"""Median history entries per active project on the Projects screen.

Hand-calculated first: active projects carry 3, 2, 1, and 4
recorded history entries (creation plus renames), sorted
1, 2, 3, 4, so the median is (2 + 3) / 2 = 2.50 entries. A
merged project (creation plus merge = 2 entries) and a withdrawn
project (creation plus withdrawal = 2 entries) stay out; counting
them would give 1, 2, 2, 2, 3, 4 and a median of 2.00 instead.
With no active project the median is undefined, never 0; one
active project with only its creation entry gives a true 1.00.
"""

import csv
import io
import unittest

from tests.http_helper import HttpDay


class ProjectsMedianHistoryTest(unittest.TestCase):
    def test_median_history_entries_per_active_project(self) -> None:
        day = HttpDay()
        try:
            store = day.store
            alpha = store.create_project("Alpha4939", "QA lead")
            store.rename_project(alpha["id"], "Alpha4939b", "QA lead")
            store.rename_project(alpha["id"], "Alpha4939c", "QA lead")
            beta = store.create_project("Beta4939", "QA lead")
            store.rename_project(beta["id"], "Beta4939b", "QA lead")
            store.create_project("Gamma4939", "QA lead")
            delta = store.create_project("Delta4939", "QA lead")
            store.rename_project(delta["id"], "Delta4939b", "QA lead")
            store.rename_project(delta["id"], "Delta4939c", "QA lead")
            store.rename_project(delta["id"], "Delta4939d", "QA lead")
            merged = store.create_project("Merged4939", "QA lead")
            store.merge_projects(merged["id"], alpha["id"], "QA lead", "same client")
            withdrawn = store.create_project("Withdrawn4939", "QA lead")
            store.withdraw_project(withdrawn["id"], "QA lead", "client left")
            counts: dict[int, int] = {}
            for entry in store.project_history():
                if entry["project_id"] is not None:
                    counts[entry["project_id"]] = counts.get(entry["project_id"], 0) + 1
            active_counts = sorted(
                counts.get(p["id"], 0)
                for p in store.list_projects()
                if not p["merged_into_id"] and not p["withdrawn_at"]
            )
            self.assertEqual(active_counts, [1, 2, 3, 4])
            status, page = day.get("/projects")
            self.assertEqual(status, 200)
            self.assertIn("Median history entries per active project 2.50", page)
            status, sheet = day.get("/projects/print")
            self.assertEqual(status, 200)
            self.assertIn("Median history entries per active project 2.50", sheet)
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
                self.assertEqual(row[5], "2.50")
                self.assertEqual(row[6], "4.00")
        finally:
            day.close()

    def test_no_active_project_median_undefined(self) -> None:
        day = HttpDay()
        try:
            status, page = day.get("/projects")
            self.assertEqual(status, 200)
            self.assertIn("Median history entries per active project undefined", page)
            status, sheet = day.get("/projects/print")
            self.assertEqual(status, 200)
            self.assertIn("Median history entries per active project undefined", sheet)
            status, raw = day.get("/projects.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(rows[0][-2], "median_history_entries_per_active_project")
            self.assertEqual(len(rows), 1)
        finally:
            day.close()

    def test_one_active_project_creation_only(self) -> None:
        day = HttpDay()
        try:
            day.store.create_project("Solo4939", "QA lead")
            status, page = day.get("/projects")
            self.assertEqual(status, 200)
            self.assertIn("Median history entries per active project 1.00", page)
            status, raw = day.get("/projects.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(rows[1][5], "1.00")
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
