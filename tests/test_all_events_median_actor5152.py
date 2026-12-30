"""Median recorded events per actor beside the event log.

Hand-calculated first: Alpha5152 records 3 events, Beta5152 1,
Gamma5152 2; an event with no recorded actor stays outside the
median (unit rows below) and no quiet actor is invented as a
zero. Counts sorted 1/2/3, median 2.00 beside Events 6, in print
and on every CSV row. Delta5152 then records 4 more: counts
1/2/3/4, median (2+3)/2 = 2.50 beside Events 10. With no event at all the
median is undefined, never 0, and the CSV is its header only, the
new column last.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.import_csv import parse_csv
from labelward.pages.all_events_print import (
    median_events_per_actor,
    median_events_per_actor_text,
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


def _entry(actor: str) -> dict[str, str]:
    return {
        "batch_name": "Batch5152",
        "task_id": "t-1",
        "kind": "task_excluded",
        "detail": "detail",
        "actor": actor,
        "created_at": "2026-12-30T00:00:00+00:00",
    }


class MedianEventsPerActor5152Test(unittest.TestCase):
    def test_unit_counts(self) -> None:
        self.assertIsNone(median_events_per_actor([]))
        self.assertEqual(median_events_per_actor_text([]), "undefined")
        blank = [_entry(""), _entry("  ")]
        self.assertIsNone(median_events_per_actor(blank))
        odd = [_entry("Alpha5152")] * 3 + [_entry("Beta5152")]
        odd += [_entry("Gamma5152")] * 2 + [_entry("")]
        self.assertEqual(median_events_per_actor(odd), Fraction(2))
        even = odd + [_entry("Delta5152")] * 4
        self.assertEqual(median_events_per_actor(even), Fraction(5, 2))
        self.assertEqual(median_events_per_actor_text(even), "2.50")

    def test_register_print_and_csv(self) -> None:
        day = HttpDay()
        try:
            status, sheet = day.get("/all-events/print")
            self.assertEqual(status, 200)
            self.assertIn("Events 0", sheet)
            self.assertIn("Median events per actor: undefined", sheet)
            status, raw = day.get("/all-events.csv")
            self.assertEqual(status, 200)
            self.assertEqual(list(csv.reader(io.StringIO(raw))), [HEADER])

            text = "id,text\n" + "".join(f"t-{n},row {n}\n" for n in range(1, 11))
            result = parse_csv(text, LABELS)
            self.assertFalse(result["errors"])
            batch_id, _ = day.store.create_batch_from_import(
                "Batch5152", "classification", LABELS, "csv", result
            )
            assert isinstance(batch_id, int)
            items = {
                item["external_id"]: int(item["id"])
                for item in day.store.list_items(batch_id)
            }
            actors = ["Alpha5152"] * 3 + ["Beta5152"] + ["Gamma5152"] * 2
            for number, actor in enumerate(actors, start=1):
                day.store.exclude_item(items[f"t-{number}"], "reason5152", actor)

            status, sheet = day.get("/all-events/print")
            self.assertEqual(status, 200)
            self.assertIn("Events 6", sheet)
            self.assertIn("Median events per actor: 2.00", sheet)
            status, raw = day.get("/all-events.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(rows[0], HEADER)
            self.assertEqual(len(rows), 1 + 6)
            self.assertEqual([r[6] for r in rows[1:]], ["2.00"] * 6)
            # One named batch carrying all 6 events: median 6.00.
            self.assertEqual([r[7] for r in rows[1:]], ["6.00"] * 6)

            for number in range(7, 11):
                day.store.exclude_item(items[f"t-{number}"], "reason5152", "Delta5152")
            status, sheet = day.get("/all-events/print")
            self.assertEqual(status, 200)
            self.assertIn("Events 10", sheet)
            self.assertIn("Median events per actor: 2.50", sheet)
            status, raw = day.get("/all-events.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(rows[0], HEADER)
            self.assertEqual(len(rows), 1 + 10)
            self.assertEqual([r[6] for r in rows[1:]], ["2.50"] * 10)
            self.assertEqual([r[7] for r in rows[1:]], ["10.00"] * 10)
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
