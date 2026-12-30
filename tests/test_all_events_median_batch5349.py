"""Median recorded events per batch beside the event log.

Hand-calculated first: Alpha5349 carries 3 recorded events,
Beta5349 1, Gamma5349 2; an event recorded with no batch stays
outside the median (unit rows below) and a batch with no recorded
event is not invented as a zero. Counts sorted 1/2/3, median 2.00
beside Events 6, in print and on every CSV row. Delta5349 then
carries 4 more: counts 1/2/3/4, median (2+3)/2 = 2.50 beside
Events 10. With no event at all the median is undefined, never
0, and the CSV is its header only, the new column last.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.import_csv import parse_csv
from labelward.pages.all_events_print import (
    median_events_per_batch,
    median_events_per_batch_text,
)
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral"]
HEADER = [
    "batch",
    "task",
    "kind",
    "detail",
    "by",
    "when",
    "median_events_per_actor",
    "median_events_per_batch",
]


def _entry(batch: str) -> dict[str, str]:
    return {
        "batch_name": batch,
        "task_id": "t-1",
        "kind": "task_excluded",
        "detail": "detail",
        "actor": "Lead5349",
        "created_at": "2026-12-30T00:00:00+00:00",
    }


class MedianEventsPerBatch5349Test(unittest.TestCase):
    def test_unit_counts(self) -> None:
        self.assertIsNone(median_events_per_batch([]))
        self.assertEqual(median_events_per_batch_text([]), "undefined")
        no_batch = [_entry("not recorded"), _entry("  ")]
        self.assertIsNone(median_events_per_batch(no_batch))
        odd = [_entry("Alpha5349")] * 3 + [_entry("Beta5349")]
        odd += [_entry("Gamma5349")] * 2 + [_entry("not recorded")]
        self.assertEqual(median_events_per_batch(odd), Fraction(2))
        even = odd + [_entry("Delta5349")] * 4
        self.assertEqual(median_events_per_batch(even), Fraction(5, 2))
        self.assertEqual(median_events_per_batch_text(even), "2.50")

    def _batch_with_events(self, day: HttpDay, name: str, events: int) -> None:
        text = "id,text\n" + "".join(f"t-{n},row {n}\n" for n in range(1, events + 1))
        result = parse_csv(text, LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = day.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        for item in day.store.list_items(batch_id):
            day.store.exclude_item(int(item["id"]), "reason5349", "Lead5349")

    def test_register_print_and_csv(self) -> None:
        day = HttpDay()
        try:
            status, sheet = day.get("/all-events/print")
            self.assertEqual(status, 200)
            self.assertIn("Events 0", sheet)
            self.assertIn("Median events per batch: undefined", sheet)
            status, raw = day.get("/all-events.csv")
            self.assertEqual(status, 200)
            self.assertEqual(list(csv.reader(io.StringIO(raw))), [HEADER])

            self._batch_with_events(day, "Alpha5349", 3)
            self._batch_with_events(day, "Beta5349", 1)
            self._batch_with_events(day, "Gamma5349", 2)

            status, sheet = day.get("/all-events/print")
            self.assertEqual(status, 200)
            self.assertIn("Events 6", sheet)
            self.assertIn("Median events per batch: 2.00", sheet)
            status, raw = day.get("/all-events.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(rows[0], HEADER)
            self.assertEqual(len(rows), 1 + 6)
            self.assertEqual([r[7] for r in rows[1:]], ["2.00"] * 6)

            self._batch_with_events(day, "Delta5349", 4)
            status, sheet = day.get("/all-events/print")
            self.assertEqual(status, 200)
            self.assertIn("Events 10", sheet)
            self.assertIn("Median events per batch: 2.50", sheet)
            status, raw = day.get("/all-events.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(rows[0], HEADER)
            self.assertEqual(len(rows), 1 + 10)
            self.assertEqual([r[7] for r in rows[1:]], ["2.50"] * 10)
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
