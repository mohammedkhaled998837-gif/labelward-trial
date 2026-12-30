"""Median reassigned assignments per actor beside the batch register.

Hand-calculated first: Alpha5168 reassigns 3 pending assignments,
Beta5168 reassigns 1 and Gamma5168 reassigns 2 in the same batch,
with one more reassignment carrying no recorded actor. Named counts
sorted 1/2/3, so the median is 2.00 beside Reassigned assignments 7,
on the printed register and every CSV row. Adding Delta5168 with 4
reassignments makes counts 1/2/3/4 and the even median
(2+3)/2 = 2.50 beside Reassigned assignments 11. A batch with no
reassignment is undefined, never 0, CSV header only.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.importers import parse_csv
from labelward.pages.reassigned_assignments_print import (
    median_reassigned_assignments_per_actor,
)
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def make_batch(day: HttpDay, name: str) -> int:
    result = parse_csv("id,text\nt-1,one\nt-2,two\nt-3,three\nt-4,four\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = day.store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    return int(batch_id)


class ReassignedMedianActorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.main = make_batch(self.day, "Reassigned median main")
        self.empty = make_batch(self.day, "Reassigned median empty")
        self.sara, _ = self.store.add_labeler("Sara5168")
        self.omar, _ = self.store.add_labeler("Omar5168")
        self.mona, _ = self.store.add_labeler("Mona5168")
        outcome = self.store.assign_batch(
            self.main, [self.sara["id"], self.omar["id"]], 1
        )
        self.assertEqual(outcome["created"], 5)
        self.assignment_id = int(
            next(
                assignment["id"]
                for assignment in self.store.assignments_for_labeler(self.sara["id"])
                if assignment["batch_id"] == self.main
                and assignment["external_id"] == "t-1"
            )
        )
        self.current_id = int(self.sara["id"])

    def tearDown(self) -> None:
        self.day.close()

    def _reassign(self, actor: str | None, count: int) -> None:
        for _ in range(count):
            target = self.mona if self.current_id == self.sara["id"] else self.sara
            self.store.reassign_assignment(
                self.assignment_id, int(target["id"]), actor=actor
            )
            self.current_id = int(target["id"])

    def _csv_rows(self, batch_id: int) -> list[list[str]]:
        status, raw = self.day.get(f"/batch/{batch_id}/reassigned-assignments.csv")
        self.assertEqual(status, 200)
        return list(csv.reader(io.StringIO(raw)))

    def test_empty_undefined(self) -> None:
        status, sheet = self.day.get(
            f"/batch/{self.empty}/reassigned-assignments/print"
        )
        self.assertEqual(status, 200)
        self.assertIn("Reassigned assignments 0", sheet)
        self.assertIn("Median reassigned assignments per actor: undefined", sheet)
        self.assertEqual(
            self._csv_rows(self.empty),
            [
                [
                    "detail",
                    "reassigned_by",
                    "when",
                    "median_reassigned_assignments_per_actor",
                ]
            ],
        )

    def test_median_odd_then_even(self) -> None:
        self._reassign("Alpha5168", 3)
        self._reassign("Beta5168", 1)
        self._reassign("Gamma5168", 2)
        self._reassign(None, 1)

        status, sheet = self.day.get(f"/batch/{self.main}/reassigned-assignments/print")
        self.assertEqual(status, 200)
        self.assertIn("Reassigned assignments 7", sheet)
        self.assertIn("Median reassigned assignments per actor: 2.00", sheet)
        rows = self._csv_rows(self.main)
        self.assertEqual(rows[0][-1], "median_reassigned_assignments_per_actor")
        self.assertEqual([row[-1] for row in rows[1:]], ["2.00"] * 7)

        self._reassign("Delta5168", 4)

        status, sheet = self.day.get(f"/batch/{self.main}/reassigned-assignments/print")
        self.assertEqual(status, 200)
        self.assertIn("Reassigned assignments 11", sheet)
        self.assertIn("Median reassigned assignments per actor: 2.50", sheet)
        rows = self._csv_rows(self.main)
        self.assertEqual([row[-1] for row in rows[1:]], ["2.50"] * 11)

    def test_unit_unrecorded_actor_outside(self) -> None:
        def entry(actor: str | None) -> dict[str, object]:
            return {"actor": actor}

        self.assertIsNone(median_reassigned_assignments_per_actor([]))
        self.assertIsNone(
            median_reassigned_assignments_per_actor([entry(None), entry("  ")])
        )
        self.assertEqual(
            median_reassigned_assignments_per_actor(
                [entry("Alpha5168"), entry("Alpha5168"), entry(None)]
            ),
            Fraction(2),
        )


if __name__ == "__main__":
    unittest.main()
