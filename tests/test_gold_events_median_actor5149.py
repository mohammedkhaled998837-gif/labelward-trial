"""Median recorded gold events per actor in one batch register.

Hand-calculated first: Alpha5149 adds three gold tasks, Beta5149
adds one, and Gamma5149 adds two. The recorded gold-event counts
per named actor are 3, 1, and 2; sorted 1/2/3, so the median is
2.00 beside Gold events 6 on the printed register and every CSV
row. Adding four gold tasks by Delta5149 makes the counts
1/2/3/4, whose even median is (2 + 3) / 2 = 2.50 beside Gold
events 10. A batch with no gold event has an undefined median,
never zero, and its CSV is header only with the median column
last.
"""

import csv
import io
import unittest
from fractions import Fraction
from typing import cast

from labelward.importers import parse_csv
from labelward.pages.gold_events_print import (
    median_gold_events_per_actor,
    median_gold_events_per_actor_text,
)
from labelward.store import Store
from labelward.store_admin_types import EventRow
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def make_batch(store: Store, name: str) -> int:
    result = parse_csv("id,text\nt-5149,one\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    assert batch_id is not None
    return int(batch_id)


def event(actor: str | None) -> EventRow:
    return cast(
        EventRow,
        {
            "id": 0,
            "batch_id": 1,
            "item_id": None,
            "kind": "gold_added",
            "actor": actor,
            "detail": "gold task added",
            "created_at": "2026-12-30T00:00:00+00:00",
        },
    )


class GoldEventsMedianActorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.batch = make_batch(self.store, "Gold median5149")
        self.empty = make_batch(self.store, "Gold median empty5149")
        for actor, count in (("Alpha5149", 3), ("Beta5149", 1), ("Gamma5149", 2)):
            for index in range(count):
                self.store.add_gold_task(
                    self.batch,
                    f"{actor}-{index}",
                    "gold text",
                    "positive",
                    actor,
                )

    def tearDown(self) -> None:
        self.day.close()

    def test_median_beside_register_and_every_csv_row(self) -> None:
        day = self.day
        status, sheet = day.get(f"/batch/{self.batch}/gold-events/print")
        self.assertEqual(status, 200)
        self.assertIn("Gold events 6", sheet)
        self.assertIn("Median gold events per actor: 2.00", sheet)

        status, raw = day.get(f"/batch/{self.batch}/gold-events.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            [
                "action",
                "detail",
                "actor",
                "when",
                "median_gold_events_per_actor",
            ],
        )
        self.assertEqual(len(rows), 1 + 6)
        self.assertEqual([row[4] for row in rows[1:]], ["2.00"] * 6)

        for index in range(4):
            self.store.add_gold_task(
                self.batch,
                f"Delta5149-{index}",
                "gold text",
                "negative",
                "Delta5149",
            )
        status, sheet = day.get(f"/batch/{self.batch}/gold-events/print")
        self.assertEqual(status, 200)
        self.assertIn("Gold events 10", sheet)
        self.assertIn("Median gold events per actor: 2.50", sheet)
        status, raw = day.get(f"/batch/{self.batch}/gold-events.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1 + 10)
        self.assertEqual([row[4] for row in rows[1:]], ["2.50"] * 10)

    def test_empty_and_unrecorded_actor_are_undefined(self) -> None:
        status, sheet = self.day.get(f"/batch/{self.empty}/gold-events/print")
        self.assertEqual(status, 200)
        self.assertIn("Gold events 0", sheet)
        self.assertIn("Median gold events per actor: undefined", sheet)
        status, raw = self.day.get(f"/batch/{self.empty}/gold-events.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows,
            [
                [
                    "action",
                    "detail",
                    "actor",
                    "when",
                    "median_gold_events_per_actor",
                ]
            ],
        )
        self.assertIsNone(median_gold_events_per_actor([]))
        self.assertIsNone(median_gold_events_per_actor([event(None), event("  ")]))
        self.assertEqual(
            median_gold_events_per_actor_text([event(None), event("  ")]),
            "undefined",
        )

    def test_median_helper_odd_even_and_single(self) -> None:
        self.assertEqual(
            median_gold_events_per_actor(
                [event("A"), event("A"), event("B"), event("C"), event("C"), event("C")]
            ),
            Fraction(2),
        )
        self.assertEqual(
            median_gold_events_per_actor(
                [event("A"), event("A"), event("A"), event("A"), event("B")]
            ),
            Fraction(5, 2),
        )
        self.assertEqual(
            median_gold_events_per_actor([event("A")] * 5),
            Fraction(5),
        )


if __name__ == "__main__":
    unittest.main()
