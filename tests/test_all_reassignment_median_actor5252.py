"""Median reassignment decisions per actor across batches.

Hand-calculated first: Lead5252 records 3 reassignment decisions
across two batches, Dana5252 records 2 and Mona5252 records 1,
and one removal records no actor, so the per-actor counts sort
to 1/2/3 and the median is 2.00 beside Decisions 7 on the
printable register and every CSV row. Adding Delta5252 with 4
decisions makes the counts 1/2/3/4 and the even median
(2 + 3) / 2 = 2.50 beside Decisions 11. A decision with no
recorded actor stays outside, an actor with no recorded decision
is not invented as a zero, and with no named actor at all the
median is undefined, never 0. Unit counts 7/1/7/12 sort to
1/7/7/12, median 7.
"""

import csv
import io
import unittest
from fractions import Fraction
from typing import cast

from labelward.import_csv import parse_csv
from labelward.pages.all_reassignment_decisions_print import (
    median_all_reassignment_decisions_per_actor,
)
from labelward.store_work_manage import ReassignmentDecisionRow4020
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def entries(counts: dict[str | None, int]) -> list[ReassignmentDecisionRow4020]:
    rows: list[ReassignmentDecisionRow4020] = []
    for actor, count in counts.items():
        for _ in range(count):
            rows.append(
                cast(
                    ReassignmentDecisionRow4020,
                    {
                        "kind": "assignment_reassigned",
                        "batch_name": "Batch5252",
                        "detail": "task t-1",
                        "actor": actor,
                        "created_at": "2027-01-01T00:00:00+00:00",
                    },
                )
            )
    return rows


class AllReassignmentMedianActor5252Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def batch(self, name: str) -> tuple[dict[str, int], int]:
        result = parse_csv("id,text\nt-1,one\nt-2,two\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        sara, _ = self.store.add_labeler(f"Sara-{name}")
        omar, _ = self.store.add_labeler(f"Omar-{name}")
        mona, _ = self.store.add_labeler(f"Mona-{name}")
        self.store.assign_batch(batch_id, [sara["id"], omar["id"]], 0)
        items = {
            row["external_id"]: row["id"] for row in self.store.list_items(batch_id)
        }
        assignments: dict[str, int] = {}
        for external in ("t-1", "t-2"):
            assignment = self.store.db.execute(
                "SELECT id FROM assignments WHERE item_id = ?",
                (items[external],),
            ).fetchone()
            assignments[external] = int(assignment["id"])
        return assignments, int(mona["id"])

    def reassign_both(self, name: str, actor: str) -> None:
        assignments, mona = self.batch(name)
        self.store.reassign_assignment(assignments["t-1"], mona, actor)
        self.store.reassign_assignment(assignments["t-2"], mona, actor)

    def test_median_unit_counts(self) -> None:
        self.assertEqual(
            median_all_reassignment_decisions_per_actor(
                entries({"A5252": 7, "B5252": 1, "C5252": 7, "D5252": 12, None: 5})
            ),
            Fraction(7),
        )
        self.assertEqual(
            median_all_reassignment_decisions_per_actor(
                entries({"A5252": 3, "B5252": 4})
            ),
            Fraction(7, 2),
        )
        self.assertIsNone(median_all_reassignment_decisions_per_actor([]))
        self.assertIsNone(
            median_all_reassignment_decisions_per_actor(entries({None: 2, "  ": 1}))
        )

    def test_median_on_print_and_csv(self) -> None:
        status, sheet = self.day.get("/reassignment-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn(
            "Median reassignment decisions per actor across batches: undefined",
            sheet,
        )
        status, raw = self.day.get("/reassignment-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows,
            [
                [
                    "action",
                    "batch",
                    "detail",
                    "by",
                    "when",
                    "median_reassignment_decisions_per_batch",
                    "median_all_reassignment_decisions_per_actor",
                ]
            ],
        )

        self.reassign_both("Alpha5252", "Lead5252")
        assignments_b, mona_b = self.batch("Beta5252")
        self.store.reassign_assignment(assignments_b["t-1"], mona_b, "Lead5252")
        self.store.reassign_assignment(assignments_b["t-2"], mona_b, "Dana5252")
        assignments_c, mona_c = self.batch("Gamma5252")
        self.store.reassign_assignment(assignments_c["t-1"], mona_c, "Dana5252")
        self.store.reassign_assignment(assignments_c["t-2"], mona_c, "Mona5252")
        assignments_d, _ = self.batch("Delta5252x")
        self.assertTrue(self.store.remove_assignment(assignments_d["t-1"]))

        status, sheet = self.day.get("/reassignment-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 7", sheet)
        self.assertIn(
            "Median reassignment decisions per actor across batches: 2.00",
            sheet,
        )

        status, raw = self.day.get("/reassignment-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 8)
        self.assertEqual([row[6] for row in rows[1:]], ["2.00"] * 7)

        self.reassign_both("Epsilon5252", "Delta5252")
        self.reassign_both("Zeta5252", "Delta5252")

        status, sheet = self.day.get("/reassignment-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 11", sheet)
        self.assertIn(
            "Median reassignment decisions per actor across batches: 2.50",
            sheet,
        )
        status, raw = self.day.get("/reassignment-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 12)
        self.assertEqual([row[6] for row in rows[1:]], ["2.50"] * 11)


if __name__ == "__main__":
    unittest.main()
