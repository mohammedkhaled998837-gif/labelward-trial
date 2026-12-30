"""Median assignments per active labeler on the Labelers roster.

Hand-calculated first: active labelers hold 9, 2, 4, and 0
assignments, sorted 0, 2, 4, 9, so the median is (2 + 4) / 2 =
3.00 beside 15 active assignments. A labeler recorded as left
holds 20 assignments and stays out of the median, so it stays
3.00. With no active labeler the median is undefined, never 0;
active labelers holding no assignments give a true 0.00.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from labelward.labelers_sheet import median_assignments_per_active_labeler
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def give_assignments(day: HttpDay, name: str, count: int, labeler_id: int) -> None:
    lines = ["id,text"] + [f"{name}-{i},message {i}" for i in range(1, count + 1)]
    result = parse_csv("\n".join(lines) + "\n", LABELS)
    assert not result["errors"]
    batch_id, _ = day.store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    assert isinstance(batch_id, int)
    day.store.assign_batch(batch_id, [labeler_id], 0)


class RosterMedianAssignmentsTest(unittest.TestCase):
    def test_median_assignments_per_active_labeler(self) -> None:
        day = HttpDay()
        try:
            store = day.store
            sara, _ = store.add_labeler("Sara4910")
            omar, _ = store.add_labeler("Omar4910")
            nadia, _ = store.add_labeler("Nadia4910")
            store.add_labeler("Karl4910")
            give_assignments(day, "sara batch", 9, sara["id"])
            give_assignments(day, "omar batch", 2, omar["id"])
            give_assignments(day, "nadia batch", 4, nadia["id"])
            left, _ = store.add_labeler("Left4910", joined_date="2026-01-01")
            give_assignments(day, "left batch", 20, left["id"])
            store.mark_labeler_left(left["id"], "moved away", "QA lead", "2027-01-15")
            status, page = day.get("/labelers")
            self.assertEqual(status, 200)
            self.assertIn("Median assignments per active labeler 3.00", page)
            status, sheet = day.get("/labelers/print")
            self.assertEqual(status, 200)
            self.assertIn("Median assignments per active labeler 3.00", sheet)
            status, raw, _ = day.request("GET", "/labelers.csv")
            self.assertEqual(status, 200)
            rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))
            self.assertEqual(len(rows), 5)
            for row in rows:
                self.assertEqual(row["median_assignments_per_active_labeler"], "3.00")
        finally:
            day.close()

    def test_odd_empty_and_true_zero(self) -> None:
        rows = [
            {
                "labeler": "A",
                "standing": "active",
                "joined": "",
                "assignments": 5,
                "open": 0,
            },
            {
                "labeler": "B",
                "standing": "active",
                "joined": "",
                "assignments": 1,
                "open": 0,
            },
            {
                "labeler": "C",
                "standing": "active",
                "joined": "",
                "assignments": 9,
                "open": 0,
            },
        ]
        self.assertEqual(str(median_assignments_per_active_labeler(rows)), "5")
        self.assertIsNone(median_assignments_per_active_labeler([]))
        left_only = [
            {
                "labeler": "L",
                "standing": "left 2027-01-15: moved (recorded by QA)",
                "joined": "",
                "assignments": 20,
                "open": 0,
            }
        ]
        self.assertIsNone(median_assignments_per_active_labeler(left_only))
        zero = [
            {
                "labeler": "Z",
                "standing": "active",
                "joined": "",
                "assignments": 0,
                "open": 0,
            }
        ]
        self.assertEqual(str(median_assignments_per_active_labeler(zero)), "0")


if __name__ == "__main__":
    unittest.main()
