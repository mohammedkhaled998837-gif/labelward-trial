"""Median labeler status decisions per named actor beside the register.

Worked example first: Alpha5124 records three departure /
reactivation decisions, Gamma5124 records two, and Beta5124
records one, so the named-actor counts are 3, 2, and 1; sorted
1/2/3, the median is 2.00 beside Departures and reactivations 6.
Delta5124 then records four, making the counts 4, 3, 2, and 1;
sorted 1/2/3/4, the even median is (2 + 3) / 2 = 2.50 beside
Departures and reactivations 10. Before any decision the median
is undefined and the CSV is header only. A decision with no
recorded actor stays outside the median rather than being
invented as a named actor or a zero.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.pages.labeler_status_history_print import (
    median_labeler_status_decisions_per_actor,
)
from labelward.store_admin_types import EventRow
from tests.http_helper import HttpDay


def entry(actor: str | None) -> EventRow:
    return {
        "id": 1,
        "batch_id": None,
        "item_id": None,
        "kind": "labeler_left",
        "actor": actor,
        "detail": "left",
        "created_at": "2026-12-30T00:00:00+00:00",
    }


class LabelerStatusMedianDecisionsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.labeler_number = 0

    def tearDown(self) -> None:
        self.day.close()

    def decide(self, actor: str, count: int) -> None:
        self.labeler_number += 1
        labeler, _ = self.store.add_labeler(f"Worker5124-{self.labeler_number}")
        for index in range(count):
            if index % 2 == 0:
                self.store.mark_labeler_left(labeler["id"], "away", actor)
            else:
                self.store.reactivate_labeler(labeler["id"], "back", actor)

    def test_median_beside_register_and_csv(self) -> None:
        status, empty = self.day.get("/labelers/status-history/print")
        self.assertEqual(status, 200)
        self.assertIn("Median labeler status decisions per actor: undefined", empty)
        status, empty_csv = self.day.get("/labelers/status-history.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(empty_csv)))
        self.assertEqual(
            rows,
            [
                [
                    "action",
                    "detail",
                    "by",
                    "when",
                    "median_labeler_status_decisions_per_actor",
                ]
            ],
        )

        self.decide("Alpha5124", 3)
        self.decide("Gamma5124", 2)
        self.decide("Beta5124", 1)
        status, sheet = self.day.get("/labelers/status-history/print")
        self.assertEqual(status, 200)
        self.assertIn("Departures and reactivations 6", sheet)
        self.assertIn("Median labeler status decisions per actor: 2.00", sheet)
        status, text = self.day.get("/labelers/status-history.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 7)
        self.assertEqual([r[4] for r in rows[1:]], ["2.00"] * 6)

        self.decide("Delta5124", 4)
        status, sheet = self.day.get("/labelers/status-history/print")
        self.assertEqual(status, 200)
        self.assertIn("Departures and reactivations 10", sheet)
        self.assertIn("Median labeler status decisions per actor: 2.50", sheet)
        status, text = self.day.get("/labelers/status-history.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 11)
        self.assertEqual([r[4] for r in rows[1:]], ["2.50"] * 10)

    def test_unrecorded_actor_outside_median(self) -> None:
        self.assertIsNone(median_labeler_status_decisions_per_actor([]))
        self.assertIsNone(median_labeler_status_decisions_per_actor([entry(None)]))
        self.assertIsNone(median_labeler_status_decisions_per_actor([entry("  ")]))
        self.assertEqual(
            median_labeler_status_decisions_per_actor(
                [entry("Alpha5124"), entry("Alpha5124"), entry(None)]
            ),
            Fraction(2),
        )


if __name__ == "__main__":
    unittest.main()
