"""Median deleted batches per recorded detail beside the register.

Hand-calculated first: delete a batch named GoneA5489 three times
(re-imported between deletions), GoneB5489 once and GoneC5489
twice; Kept5489 stays standing and is outside the register, not
an invented zero. Per-detail deletion counts are 3/1/2, sorted
1/2/3, so the median is 2.00 beside "Deleted batches 6" on the
home screen and the printable sheet, and the last CSV column is
2.00 on all 6 rows. Before any deletion it is undefined on
screen and sheet, and the CSV is header only ending in
median_deleted_batches_per_recorded_detail. Unit: counts 1/2 give
the exact Fraction 3/2; a deletion with no recorded detail is
excluded; no recorded detail at all gives None, never 0.
"""

import csv
import io
import unittest
from fractions import Fraction
from typing import cast

from labelward.importers import parse_csv
from labelward.pages.deleted_batches_print import (
    median_deleted_batches_per_recorded_detail,
)
from labelward.store import Store
from labelward.store_admin_types import EventRow
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral"]


def make_batch(store: Store, name: str) -> int:
    result = parse_csv("id,text\n1,one\n2,two\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    return int(batch_id)


def event(detail: str | None) -> EventRow:
    return cast("EventRow", {"detail": detail})


class DeletedMedian5489Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def test_unit_exact_fraction_excluded_and_undefined(self) -> None:
        self.assertEqual(
            median_deleted_batches_per_recorded_detail(
                [event("a"), event("b"), event("b"), event(None)]
            ),
            Fraction(3, 2),
        )
        self.assertIsNone(median_deleted_batches_per_recorded_detail([]))
        self.assertIsNone(median_deleted_batches_per_recorded_detail([event(None)]))

    def test_hand_3_1_2_median_2_beside_register(self) -> None:
        day = self.day
        # Empty register first: undefined, CSV header only.
        status, home = day.get("/")
        self.assertEqual(status, 200)
        self.assertIn(
            "Median deleted batches per recorded detail: undefined",
            home,
        )
        status, sheet = day.get("/batches/deleted/print")
        self.assertEqual(status, 200)
        self.assertIn("Deleted batches 0", sheet)
        self.assertIn(
            "Median deleted batches per recorded detail: undefined",
            sheet,
        )
        status, raw = day.get("/batches/deleted.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][-1], "median_deleted_batches_per_recorded_detail")

        for name, times in (
            ("GoneA5489", 3),
            ("GoneB5489", 1),
            ("GoneC5489", 2),
        ):
            for _ in range(times):
                batch_id = make_batch(self.store, name)
                self.store.delete_batch(batch_id, name)
        make_batch(self.store, "Kept5489")

        status, home = day.get("/")
        self.assertEqual(status, 200)
        self.assertIn("Median deleted batches per recorded detail: 2.00", home)
        self.assertIn("NIST/SEMATECH e-Handbook 1.3.5.1", home)

        status, sheet = day.get("/batches/deleted/print")
        self.assertEqual(status, 200)
        self.assertIn("Deleted batches 6", sheet)
        self.assertIn("Median deleted batches per recorded detail: 2.00", sheet)
        self.assertNotIn("Kept5489", sheet)

        status, raw = day.get("/batches/deleted.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1 + 6)
        self.assertEqual(
            rows[0],
            [
                "event",
                "detail",
                "by",
                "when",
                "median_deleted_batches_per_recorded_detail",
            ],
        )
        self.assertEqual([row[-1] for row in rows[1:]], ["2.00"] * 6)
        self.assertNotIn("Kept5489", raw)


if __name__ == "__main__":
    unittest.main()
