"""Median recorded exclusion events per actor in one batch register.

Hand-calculated first: Alpha5178 excludes three tasks, Beta5178
excludes one, and Gamma5178 excludes one task and un-excludes it.
The recorded exclusion-event counts per named actor are 3, 1, and
2; sorted 1/2/3, so the median is 2.00 beside Exclusion events 6
on the printed register and every CSV row. Adding four recorded
events by Delta5178 makes the counts 1/2/3/4, whose even median
is (2 + 3) / 2 = 2.50 beside Exclusion events 10. A batch with
no exclusion event has an undefined median, never zero, and its
CSV is header only with the median column last.
"""

import csv
import io
import unittest
from fractions import Fraction
from typing import cast

from labelward.importers import parse_csv
from labelward.pages.exclusions_print import (
    median_exclusion_events_per_actor,
    median_exclusion_events_per_actor_text,
)
from labelward.store import Store
from labelward.store_admin_types import EventRow
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def make_batch(store: Store, name: str) -> int:
    rows = "".join(f"t-{index},task {index}\n" for index in range(1, 9))
    result = parse_csv("id,text\n" + rows, LABELS)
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
            "kind": "task_excluded",
            "actor": actor,
            "detail": "task t-1",
            "created_at": "2026-12-30T00:00:00+00:00",
        },
    )


class ExclusionsMedianActorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.batch = make_batch(self.store, "Exclusions median5178")
        self.empty = make_batch(self.store, "Exclusions median empty5178")
        self.items = {
            item["external_id"]: item["id"]
            for item in self.store.list_items(self.batch)
        }
        for task in ("t-1", "t-2", "t-3"):
            self.store.exclude_item(self.items[task], "not usable", "Alpha5178")
        self.store.exclude_item(self.items["t-4"], "not usable", "Beta5178")
        self.store.exclude_item(self.items["t-5"], "not usable", "Gamma5178")
        self.assertTrue(self.store.unexclude_item(self.items["t-5"], "Gamma5178"))

    def tearDown(self) -> None:
        self.day.close()

    def test_median_beside_register_and_every_csv_row(self) -> None:
        day = self.day
        status, sheet = day.get(f"/batch/{self.batch}/exclusions/print")
        self.assertEqual(status, 200)
        self.assertIn("Exclusion events 6", sheet)
        self.assertIn("Median exclusion events per actor: 2.00", sheet)

        status, raw = day.get(f"/batch/{self.batch}/exclusions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            [
                "action",
                "detail",
                "actor",
                "when",
                "median_exclusion_events_per_actor",
            ],
        )
        self.assertEqual(len(rows), 1 + 6)
        self.assertEqual([row[4] for row in rows[1:]], ["2.00"] * 6)

        self.store.exclude_item(self.items["t-6"], "not usable", "Delta5178")
        self.assertTrue(self.store.unexclude_item(self.items["t-6"], "Delta5178"))
        self.store.exclude_item(self.items["t-6"], "not usable", "Delta5178")
        self.store.exclude_item(self.items["t-7"], "not usable", "Delta5178")

        status, sheet = day.get(f"/batch/{self.batch}/exclusions/print")
        self.assertEqual(status, 200)
        self.assertIn("Exclusion events 10", sheet)
        self.assertIn("Median exclusion events per actor: 2.50", sheet)

        status, raw = day.get(f"/batch/{self.batch}/exclusions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1 + 10)
        self.assertEqual([row[4] for row in rows[1:]], ["2.50"] * 10)

    def test_empty_batch_and_unrecorded_actor(self) -> None:
        day = self.day
        status, sheet = day.get(f"/batch/{self.empty}/exclusions/print")
        self.assertEqual(status, 200)
        self.assertIn("Exclusion events 0", sheet)
        self.assertIn("Median exclusion events per actor: undefined", sheet)

        status, raw = day.get(f"/batch/{self.empty}/exclusions.csv")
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
                    "median_exclusion_events_per_actor",
                ]
            ],
        )

        self.assertIsNone(median_exclusion_events_per_actor([]))
        self.assertIsNone(median_exclusion_events_per_actor([event(None), event("  ")]))
        self.assertEqual(
            median_exclusion_events_per_actor_text([event(None)]), "undefined"
        )
        self.assertEqual(
            median_exclusion_events_per_actor(
                [event("Alpha5178"), event("Alpha5178"), event(None)]
            ),
            Fraction(2),
        )


if __name__ == "__main__":
    unittest.main()
