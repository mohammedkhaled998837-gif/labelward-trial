"""Median open assignments per active labeler on the roster.

Hand-calculated first: active labelers hold 3, 1, 2 and 0 open
assignments, sorted 0/1/2/3, so the median is (1 + 2) / 2 =
1.50 on the Labelers screen, printable roster and every CSV
row. A labeler recorded as left holds 10 open and stays
outside, so the printed roster Open total is 16 including that
labeler. Adding an active labeler with 4 open makes the counts
0/1/2/3/4, so the median is 2.00 and printed Open is 20. With no
active labeler the median is undefined, never zero; active
labelers with no open work give a recorded 0.00.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.import_csv import parse_csv
from labelward.labelers_sheet import (
    RosterRow,
    median_open_assignments_per_active_labeler,
)
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def give_assignments(
    day: HttpDay, name: str, count: int, labeler_id: int, submitted: int = 0
) -> None:
    lines = ["id,text"] + [f"{name}-{i},message {i}" for i in range(1, count + 1)]
    result = parse_csv("\n".join(lines) + "\n", LABELS)
    assert not result["errors"]
    batch_id, _ = day.store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    assert isinstance(batch_id, int)
    day.store.assign_batch(batch_id, [labeler_id], 0)
    queue = day.store.assignments_for_labeler(labeler_id)
    for assignment in queue[:submitted]:
        day.store.submit(assignment["id"], [{"label": "positive"}])


class RosterMedianOpenTest(unittest.TestCase):
    def _assert_roster(self, day: HttpDay, median: str, open_total: int) -> None:
        status, page = day.get("/labelers")
        self.assertEqual(status, 200)
        self.assertIn(f"Median open assignments per active labeler {median}", page)
        status, sheet = day.get("/labelers/print")
        self.assertEqual(status, 200)
        self.assertIn(f"Open {open_total}", sheet)
        self.assertIn(f"Median open assignments per active labeler {median}", sheet)
        status, raw, _ = day.request("GET", "/labelers.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
        self.assertEqual(
            rows[0],
            [
                "labeler",
                "standing",
                "joined",
                "assignments",
                "open",
                "median_assignments_per_active_labeler",
                "median_open_assignments_per_active_labeler",
            ],
        )
        self.assertEqual({row[-1] for row in rows[1:]}, {median})

    def test_median_open_assignments_per_active_labeler(self) -> None:
        day = HttpDay()
        try:
            store = day.store
            alpha, _ = store.add_labeler("Alpha5426")
            beta, _ = store.add_labeler("Beta5426")
            gamma, _ = store.add_labeler("Gamma5426")
            store.add_labeler("Quiet5426")
            give_assignments(day, "alpha batch", 5, alpha["id"], submitted=2)
            give_assignments(day, "beta batch", 1, beta["id"])
            give_assignments(day, "gamma batch", 2, gamma["id"])
            left, _ = store.add_labeler("Left5426", joined_date="2026-01-01")
            give_assignments(day, "left batch", 10, left["id"])
            store.mark_labeler_left(left["id"], "moved away", "QA lead", "2027-01-15")
            self._assert_roster(day, "1.50", 16)

            delta, _ = store.add_labeler("Delta5426")
            give_assignments(day, "delta batch", 4, delta["id"])
            self._assert_roster(day, "2.00", 20)
        finally:
            day.close()

    def test_empty_left_only_and_true_zero(self) -> None:
        def row(name: str, standing: str, open_count: int) -> RosterRow:
            return {
                "labeler": name,
                "standing": standing,
                "joined": "",
                "assignments": open_count,
                "open": open_count,
            }

        self.assertIsNone(median_open_assignments_per_active_labeler([]))
        self.assertIsNone(
            median_open_assignments_per_active_labeler(
                [row("L", "left 2027-01-15: moved (recorded by QA)", 10)]
            )
        )
        self.assertEqual(
            median_open_assignments_per_active_labeler([row("Z", "active", 0)]),
            Fraction(0),
        )
        self.assertEqual(
            median_open_assignments_per_active_labeler(
                [row("A", "active", 3), row("B", "active", 1), row("C", "active", 2)]
            ),
            Fraction(2),
        )


if __name__ == "__main__":
    unittest.main()
