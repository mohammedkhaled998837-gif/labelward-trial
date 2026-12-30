"""Median project changes per actor on one batch's project sheet.

Hand-calculated first: on one batch Lead5385 records 3 project
changes, Dana5385 records 2 and Mona5385 records 1, sorted 1/2/3,
so the median project changes per actor for this batch is 2.00
beside Changes 6, on the printed sheet and every CSV row. Karl5385
then records 4 more changes, counts 1/2/3/4, so the even median is
(2+3)/2 = 2.50 beside Changes 10. A batch with no recorded change
is undefined, never 0, and its CSV still carries the column last.
Changes on another batch stay outside this batch's median.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from labelward.pages.batch_project_print import (
    median_batch_project_changes_per_actor,
)
from labelward.store import Store
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral"]


def make_batch(store: Store, name: str) -> int:
    result = parse_csv("id,text\n1,one\n2,two\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    return int(batch_id)


class BatchProjectMedianActorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.batch = make_batch(self.store, "Median project batch")
        self.other = make_batch(self.store, "Median project other")
        self.empty = make_batch(self.store, "Median project empty")
        plan = [
            ("Lead5385", 3),
            ("Dana5385", 2),
            ("Mona5385", 1),
        ]
        serial = 0
        for actor, count in plan:
            for _ in range(count):
                serial += 1
                answer = f"new:Project5385-{serial}" if serial % 2 else "none"
                self.store.assign_batch_project(
                    self.batch, answer, actor, f"change {serial}"
                )
        # Another batch's changes stay outside this batch's median.
        for serial in range(5):
            self.store.assign_batch_project(
                self.other,
                f"new:Other5385-{serial}" if serial % 2 else "none",
                "Outsider5385",
                f"other {serial}",
            )

    def tearDown(self) -> None:
        self.day.close()

    def test_median_beside_changes_print_and_csv(self) -> None:
        status, sheet = self.day.get(f"/batch/{self.batch}/project/print")
        self.assertEqual(status, 200)
        self.assertIn("Changes 6", sheet)
        self.assertIn("Median project changes per actor for this batch: 2.00", sheet)
        status, raw = self.day.get(f"/batch/{self.batch}/project.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            [
                "row",
                "action",
                "from",
                "to",
                "by",
                "reason",
                "when",
                "median_batch_project_changes_per_actor",
            ],
        )
        self.assertEqual(len(rows), 1 + 1 + 6)
        self.assertEqual([row[-1] for row in rows[1:]], ["2.00"] * 7)

        for serial in range(4):
            self.store.assign_batch_project(
                self.batch,
                f"new:Karl5385-{serial}" if serial % 2 else "none",
                "Karl5385",
                f"karl {serial}",
            )
        status, sheet = self.day.get(f"/batch/{self.batch}/project/print")
        self.assertEqual(status, 200)
        self.assertIn("Changes 10", sheet)
        self.assertIn("Median project changes per actor for this batch: 2.50", sheet)
        status, raw = self.day.get(f"/batch/{self.batch}/project.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1 + 1 + 10)
        self.assertEqual([row[-1] for row in rows[1:]], ["2.50"] * 11)

    def test_empty_undefined_and_unit_counts(self) -> None:
        status, sheet = self.day.get(f"/batch/{self.empty}/project/print")
        self.assertEqual(status, 200)
        self.assertIn("Changes 0", sheet)
        self.assertIn(
            "Median project changes per actor for this batch: undefined",
            sheet,
        )
        status, raw = self.day.get(f"/batch/{self.empty}/project.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1 + 1)
        self.assertEqual(len(rows[0]), 8)
        self.assertEqual(rows[0][-1], "median_batch_project_changes_per_actor")
        self.assertEqual(rows[1][-1], "undefined")

        # Unit counts by hand: 7/1/7/12 sorted 1/7/7/12, median 7;
        # unrecorded, empty and whitespace actors stay outside, and
        # the same actor with spaces around the name is one actor.
        changes = (
            [{"actor": "A5385"}] * 7
            + [{"actor": "B5385"}]
            + [{"actor": "C5385"}] * 7
            + [{"actor": "D5385"}] * 12
            + [{"actor": None}, {"actor": ""}, {"actor": "   "}]
        )
        self.assertEqual(median_batch_project_changes_per_actor(changes), 7)
        spaced = [
            {"actor": " E5385 "},
            {"actor": " E5385 "},
            {"actor": "E5385"},
            {"actor": "F5385"},
        ]
        self.assertEqual(median_batch_project_changes_per_actor(spaced), 2)
        self.assertIsNone(median_batch_project_changes_per_actor([]))
        self.assertIsNone(median_batch_project_changes_per_actor([{"actor": None}]))


if __name__ == "__main__":
    unittest.main()
