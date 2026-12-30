"""Median recorded renames per renamer beside the name history.

Hand-calculated first: Lead5387 renames the batch 3 times,
Dana5387 2, Mona5387 1, and one rename records no renamer and
stays outside the median. Counts sorted 1/2/3, median 2.00
beside Renames 7, in print and on every CSV row. Karl5387 then
renames it 4 more times: counts 1/2/3/4, median (2+3)/2 = 2.50
beside Renames 11. A batch never renamed has no named renamer,
so the median is undefined, never 0, and its CSV is the header
plus the current-name row carrying undefined, the new column
last.
"""

import csv
import io
import unittest
from fractions import Fraction
from typing import cast

from labelward.importers import parse_csv
from labelward.pages.batch_name_print import (
    median_renames_per_renamer,
    median_renames_per_renamer_text,
)
from labelward.store import Store
from labelward.store_admin_types import EventRow
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]
HEADER = ["state", "detail", "renamed_by", "when", "median_renames_per_renamer"]


def _rename(actor: str | None) -> EventRow:
    return cast(
        EventRow,
        {
            "id": 1,
            "batch_id": 1,
            "item_id": None,
            "kind": "batch_renamed",
            "actor": actor,
            "detail": "'old' -> 'new'",
            "created_at": "2026-12-30T00:00:00+00:00",
        },
    )


def make_batch(store: Store, name: str) -> int:
    result = parse_csv("id,text\nt-1,one\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    return int(batch_id)


class MedianRenamesPerRenamer5387Test(unittest.TestCase):
    def test_unit_counts(self) -> None:
        self.assertIsNone(median_renames_per_renamer([]))
        self.assertEqual(median_renames_per_renamer_text([]), "undefined")
        unnamed = [_rename(None), _rename(""), _rename("   ")]
        self.assertIsNone(median_renames_per_renamer(unnamed))
        odd = [_rename("Lead5387")] * 3 + [_rename("Dana5387")] * 2
        odd += [_rename("Mona5387"), _rename(None)]
        self.assertEqual(median_renames_per_renamer(odd), Fraction(2))
        even = odd + [_rename("Karl5387")] * 4
        self.assertEqual(median_renames_per_renamer(even), Fraction(5, 2))
        self.assertEqual(median_renames_per_renamer_text(even), "2.50")
        spaced = [_rename(" A5387 ")] * 2 + [_rename("A5387"), _rename("B5387")]
        self.assertEqual(median_renames_per_renamer(spaced), Fraction(2))

    def test_register_print_and_csv(self) -> None:
        day = HttpDay()
        try:
            batch = make_batch(day.store, "Names5387 start")
            quiet = make_batch(day.store, "Quiet5387")

            status, sheet = day.get(f"/batch/{quiet}/name-history/print")
            self.assertEqual(status, 200)
            self.assertIn("Renames 0", sheet)
            self.assertIn("Median renames per renamer: undefined", sheet)
            status, raw = day.get(f"/batch/{quiet}/name-history.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(rows[0], HEADER)
            self.assertEqual(rows[1], ["current", "Quiet5387", "", "", "undefined"])
            self.assertEqual(len(rows), 2)

            step = 0
            for actor, times in (
                ("Lead5387", 3),
                ("Dana5387", 2),
                ("Mona5387", 1),
                (None, 1),
            ):
                for _ in range(times):
                    step += 1
                    day.store.rename_batch(batch, f"Names5387 step {step}", actor)

            status, sheet = day.get(f"/batch/{batch}/name-history/print")
            self.assertEqual(status, 200)
            self.assertIn("Renames 7", sheet)
            self.assertIn("Median renames per renamer: 2.00", sheet)
            status, raw = day.get(f"/batch/{batch}/name-history.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(rows[0], HEADER)
            self.assertEqual(len(rows), 1 + 1 + 7)
            self.assertEqual([row[-1] for row in rows[1:]], ["2.00"] * 8)

            for _ in range(4):
                step += 1
                day.store.rename_batch(batch, f"Names5387 step {step}", "Karl5387")

            status, sheet = day.get(f"/batch/{batch}/name-history/print")
            self.assertEqual(status, 200)
            self.assertIn("Renames 11", sheet)
            self.assertIn("Median renames per renamer: 2.50", sheet)
            status, raw = day.get(f"/batch/{batch}/name-history.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(rows[0], HEADER)
            self.assertEqual(len(rows), 1 + 1 + 11)
            self.assertEqual([row[-1] for row in rows[1:]], ["2.50"] * 12)
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
