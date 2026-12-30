"""Median standing labeler merges per kept labeler beside the register.

Worked example first: Alpha5180 keeps three standing merges,
Beta5180 one, and Gamma5180 two, and one further merge into
Alpha5180 is undone, so the standing counts per kept labeler are
3, 1, and 2; sorted 1/2/3, the median is 2.00 beside Merges 7,
Standing 6, and Undone 1. Delta5180 then keeps four standing
merges, making the counts 3, 1, 2, and 4; sorted 1/2/3/4, the
even median is (2 + 3) / 2 = 2.50 beside Merges 11, Standing 10,
and Undone 1. Before any standing merge the median is undefined
and the CSV is header only. An undone merge stays outside the
median rather than being counted as standing or as a zero.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.pages.labeler_merges_print import (
    median_standing_labeler_merges_per_kept_labeler,
)
from labelward.store_admin_labelers import LabelerMergeRow
from tests.http_helper import HttpDay

HEADER = [
    "merge",
    "merged_id",
    "merged_name_current",
    "keep_id",
    "keep_name_current",
    "standing",
    "merged_by",
    "created_at",
    "undone_at",
    "median_standing_labeler_merges_per_kept_labeler",
]


def entry(keep_id: int, undone_at: str | None = None) -> LabelerMergeRow:
    return {
        "id": keep_id,
        "keep_id": keep_id,
        "merged_id": keep_id + 100,
        "snapshot_json": "{}",
        "merged_by": None,
        "created_at": "2026-12-30T00:00:00+00:00",
        "undone_at": undone_at,
    }


class LabelerMergesMedianKeptTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.serial = 0

    def tearDown(self) -> None:
        self.day.close()

    def keep(self, name: str) -> int:
        row, _ = self.store.add_labeler(name)
        return int(row["id"])

    def merge_into(self, keep_id: int) -> int:
        self.serial += 1
        merged, _ = self.store.add_labeler(f"Merged5180-{self.serial}")
        return int(self.store.merge_labelers(keep_id, merged["id"], "Lead5180"))

    def test_median_beside_register_counts_and_every_csv_row(self) -> None:
        status, empty = self.day.get("/labelers/merges/print")
        self.assertEqual(status, 200)
        self.assertIn("Merges 0", empty)
        self.assertIn(
            "Median standing labeler merges per kept labeler: undefined",
            empty,
        )
        status, empty_csv = self.day.get("/labelers/merges.csv")
        self.assertEqual(status, 200)
        self.assertEqual(list(csv.reader(io.StringIO(empty_csv))), [HEADER])

        alpha = self.keep("Alpha5180")
        beta = self.keep("Beta5180")
        gamma = self.keep("Gamma5180")
        for _ in range(3):
            self.merge_into(alpha)
        self.merge_into(beta)
        for _ in range(2):
            self.merge_into(gamma)
        undone = self.merge_into(alpha)
        self.assertTrue(self.store.undo_merge_labelers(undone, "Lead5180"))

        status, sheet = self.day.get("/labelers/merges/print")
        self.assertEqual(status, 200)
        self.assertIn("Merges 7", sheet)
        self.assertIn("Standing 6", sheet)
        self.assertIn("Undone 1", sheet)
        self.assertIn("Median standing labeler merges per kept labeler: 2.00", sheet)
        status, raw = self.day.get("/labelers/merges.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(rows[0], HEADER)
        self.assertEqual(len(rows), 1 + 7)
        self.assertEqual([row[9] for row in rows[1:]], ["2.00"] * 7)

        delta = self.keep("Delta5180")
        for _ in range(4):
            self.merge_into(delta)

        status, sheet = self.day.get("/labelers/merges/print")
        self.assertEqual(status, 200)
        self.assertIn("Merges 11", sheet)
        self.assertIn("Standing 10", sheet)
        self.assertIn("Undone 1", sheet)
        self.assertIn("Median standing labeler merges per kept labeler: 2.50", sheet)
        status, raw = self.day.get("/labelers/merges.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(rows[0], HEADER)
        self.assertEqual(len(rows), 1 + 11)
        self.assertEqual([row[9] for row in rows[1:]], ["2.50"] * 11)

    def test_undone_merge_outside_median(self) -> None:
        self.assertIsNone(median_standing_labeler_merges_per_kept_labeler([]))
        self.assertIsNone(
            median_standing_labeler_merges_per_kept_labeler(
                [entry(1, "2026-12-30T01:00:00+00:00")]
            )
        )
        self.assertEqual(
            median_standing_labeler_merges_per_kept_labeler(
                [
                    entry(1),
                    entry(1),
                    entry(1, "2026-12-30T01:00:00+00:00"),
                ]
            ),
            Fraction(2),
        )


if __name__ == "__main__":
    unittest.main()
