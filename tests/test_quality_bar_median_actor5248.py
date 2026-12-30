"""Median quality-bar decisions per actor in one batch.

Hand-calculated first: Alpha5248 records 3 decisions (set, clear,
set), Beta5248 records 1 (set), Gamma5248 records 2 (set, clear).
Counts 3/1/2 sorted 1/2/3, so the median is 2.00 beside Changes 6
on the printable register and every CSV row. Adding Delta5248 with
4 decisions makes counts 1/2/3/4, median (2+3)/2 = 2.50 beside
Changes 10. A batch with no decision is undefined, never zero, and
its CSV is the exact five-column header plus the current row
carrying undefined. A decision with no recorded actor stays
outside the median.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.import_csv import parse_csv
from labelward.pages.quality_bar_print import (
    median_quality_bar_decisions_per_actor,
    median_quality_bar_decisions_per_actor_text,
)
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral"]


class QualityBarMedianActorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def _batch(self, name: str) -> int:
        result = parse_csv("id,text\nt-0,first\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        return batch_id

    def test_median_quality_bar_decisions_per_actor(self) -> None:
        batch_id = self._batch("median5248")
        self.store.set_quality_bar(batch_id, 80, "Alpha5248")
        self.store.clear_quality_bar(batch_id, "Alpha5248")
        self.store.set_quality_bar(batch_id, 81, "Alpha5248")
        self.store.set_quality_bar(batch_id, 82, "Beta5248")
        self.store.set_quality_bar(batch_id, 83, "Gamma5248")
        self.store.clear_quality_bar(batch_id, "Gamma5248")

        status, sheet = self.day.get(f"/batch/{batch_id}/quality-bar/print")
        self.assertEqual(status, 200)
        self.assertIn("Changes 6", sheet)
        self.assertIn("Median quality-bar decisions per actor: 2.00", sheet)
        status, raw = self.day.get(f"/batch/{batch_id}/quality-bar.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            [
                "row_type",
                "detail",
                "actor",
                "created_at",
                "median_quality_bar_decisions_per_actor",
            ],
        )
        self.assertEqual(len(rows), 8)
        self.assertEqual([row[4] for row in rows[1:]], ["2.00"] * 7)

        for percent in (84, 85, 86, 87):
            self.store.set_quality_bar(batch_id, percent, "Delta5248")
        status, sheet = self.day.get(f"/batch/{batch_id}/quality-bar/print")
        self.assertEqual(status, 200)
        self.assertIn("Changes 10", sheet)
        self.assertIn("Median quality-bar decisions per actor: 2.50", sheet)
        status, raw = self.day.get(f"/batch/{batch_id}/quality-bar.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 12)
        self.assertEqual([row[4] for row in rows[1:]], ["2.50"] * 11)

    def test_empty_undefined_and_unrecorded_outside(self) -> None:
        batch_id = self._batch("empty5248")
        status, sheet = self.day.get(f"/batch/{batch_id}/quality-bar/print")
        self.assertEqual(status, 200)
        self.assertIn("Median quality-bar decisions per actor: undefined", sheet)
        status, raw = self.day.get(f"/batch/{batch_id}/quality-bar.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 2)
        self.assertEqual(len(rows[0]), 5)
        self.assertEqual(rows[1][0], "current")
        self.assertEqual(rows[1][4], "undefined")

        self.assertIsNone(median_quality_bar_decisions_per_actor([]))
        self.assertIsNone(
            median_quality_bar_decisions_per_actor(
                [{"actor": None}, {"actor": ""}, {"actor": "  "}]
            )
        )
        self.assertEqual(
            median_quality_bar_decisions_per_actor_text(
                [{"actor": None}, {"actor": "Solo5248"}]
            ),
            "1.00",
        )
        self.assertEqual(
            median_quality_bar_decisions_per_actor(
                [{"actor": "A5248"}, {"actor": "B5248"}, {"actor": "B5248"}]
            ),
            Fraction(3, 2),
        )


if __name__ == "__main__":
    unittest.main()
