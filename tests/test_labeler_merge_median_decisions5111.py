"""Median labeler merge decisions per named actor beside the register.

Worked example first: Alpha5111 records three merges, Beta5111
one, and Gamma5111 two, and one merge is then undone with no
actor recorded, so the named-actor counts are 3, 1, and 2; sorted
1/2/3, the median is 2.00 beside Decisions 7. Delta5111 then
records four merges, making the counts 3, 1, 2, and 4; sorted
1/2/3/4, the even median is (2 + 3) / 2 = 2.50 beside
Decisions 11. Before any decision the median is undefined and
the CSV is header only. A decision with no recorded actor stays
outside the median rather than being invented as a named actor
or a zero.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.pages.labeler_merge_decisions_print import (
    median_labeler_merge_decisions_per_actor,
)
from labelward.store_admin_labelers import LabelerMergeDecisionRow3995
from tests.http_helper import HttpDay


def entry(actor: str | None) -> LabelerMergeDecisionRow3995:
    return {
        "kind": "labelers_merged",
        "actor": actor,
        "detail": "merge",
        "created_at": "2026-12-30T00:00:00+00:00",
    }


class LabelerMergeMedianDecisionsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.serial = 0

    def tearDown(self) -> None:
        self.day.close()

    def merge(self, actor: str) -> int:
        self.serial += 1
        keep, _ = self.store.add_labeler(f"Keep5111-{self.serial}")
        merged, _ = self.store.add_labeler(f"Merged5111-{self.serial}")
        return int(self.store.merge_labelers(keep["id"], merged["id"], actor))

    def test_median_beside_register_counts_and_every_csv_row(self) -> None:
        status, empty = self.day.get("/labelers/merge-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 0", empty)
        self.assertIn("Median labeler merge decisions per actor: undefined", empty)
        status, empty_csv = self.day.get("/labelers/merge-decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(
            list(csv.reader(io.StringIO(empty_csv))),
            [
                [
                    "action",
                    "detail",
                    "by",
                    "when",
                    "median_labeler_merge_decisions_per_actor",
                ]
            ],
        )

        merge_ids = [self.merge("Alpha5111") for _ in range(3)]
        self.merge("Beta5111")
        for _ in range(2):
            self.merge("Gamma5111")
        self.assertTrue(self.store.undo_merge_labelers(merge_ids[0]))

        status, sheet = self.day.get("/labelers/merge-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 7", sheet)
        self.assertIn("Median labeler merge decisions per actor: 2.00", sheet)
        status, raw = self.day.get("/labelers/merge-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            [
                "action",
                "detail",
                "by",
                "when",
                "median_labeler_merge_decisions_per_actor",
            ],
        )
        self.assertEqual(len(rows), 1 + 7)
        self.assertEqual([row[4] for row in rows[1:]], ["2.00"] * 7)

        for _ in range(4):
            self.merge("Delta5111")

        status, sheet = self.day.get("/labelers/merge-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 11", sheet)
        self.assertIn("Median labeler merge decisions per actor: 2.50", sheet)
        status, raw = self.day.get("/labelers/merge-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1 + 11)
        self.assertEqual([row[4] for row in rows[1:]], ["2.50"] * 11)

    def test_unrecorded_actor_outside_median(self) -> None:
        self.assertIsNone(median_labeler_merge_decisions_per_actor([]))
        self.assertIsNone(median_labeler_merge_decisions_per_actor([entry(None)]))
        self.assertIsNone(median_labeler_merge_decisions_per_actor([entry("  ")]))
        self.assertEqual(
            median_labeler_merge_decisions_per_actor(
                [entry("Alpha5111"), entry("Alpha5111"), entry(None)]
            ),
            Fraction(2),
        )


if __name__ == "__main__":
    unittest.main()
