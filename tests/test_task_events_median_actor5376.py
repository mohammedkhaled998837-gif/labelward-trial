"""Median recorded task events per actor beside the task history.

Hand-calculated first: on one task, Lead5376 records 3 events
(exclude, exclude, un-exclude), Dana5376 records 2 (un-exclude,
exclude) and Mona5376 records 1 (un-exclude); an event with no
recorded actor stays outside the median (unit rows below) and an
actor with no recorded event on this task is not invented as a
zero. Counts sorted 1/2/3, median 2.00 beside Events 6, in print
and on every CSV row. Delta5376 then records 4 more events
(exclude/un-exclude twice): counts 1/2/3/4, median (2+3)/2 =
2.50 beside Events 10. With no event at all the median is
undefined, never 0, and the CSV is its header only, the new
column last.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.import_csv import parse_csv
from labelward.pages.item_history_print import (
    median_task_events_per_actor,
    median_task_events_per_actor_text,
)
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral"]
HEADER = [
    "section",
    "batch",
    "task",
    "id",
    "when",
    "kind_or_status",
    "actor",
    "detail",
    "previous_final",
    "new_final",
    "previous_version",
    "version",
    "median_task_events_per_actor",
]


def _event(actor: str | None) -> dict[str, str | None]:
    return {"actor": actor}


class MedianTaskEventsPerActor5376Test(unittest.TestCase):
    def test_unit_counts(self) -> None:
        self.assertIsNone(median_task_events_per_actor([]))
        self.assertEqual(median_task_events_per_actor_text([]), "undefined")
        unnamed = [_event(None), _event(""), _event("  ")]
        self.assertIsNone(median_task_events_per_actor(unnamed))
        odd = [_event("Lead5376")] * 3 + [_event("Dana5376")] * 2
        odd += [_event("Mona5376"), _event(None), _event(" Lead5376 ")]
        # The padded spelling is the same actor: Lead5376 has 4,
        # Dana5376 2, Mona5376 1, sorted 1/2/4, median 2.
        self.assertEqual(median_task_events_per_actor(odd), Fraction(2))
        even = odd + [_event("Delta5376")] * 4
        # Counts 1/2/4/4, median (2+4)/2 = 3.
        self.assertEqual(median_task_events_per_actor(even), Fraction(3))
        self.assertEqual(median_task_events_per_actor_text(even), "3.00")

    def test_history_print_and_csv(self) -> None:
        day = HttpDay()
        try:
            result = parse_csv("id,text\nt-5376,only task\n", LABELS)
            self.assertFalse(result["errors"])
            batch_id, _ = day.store.create_batch_from_import(
                "Alpha5376", "classification", LABELS, "csv", result
            )
            assert isinstance(batch_id, int)
            item_id = int(day.store.list_items(batch_id)[0]["id"])

            status, sheet = day.get(f"/item/{item_id}/history/print")
            self.assertEqual(status, 200)
            self.assertIn("Events 0", sheet)
            self.assertIn("Median task events per actor: undefined", sheet)
            status, raw = day.get(f"/item/{item_id}/history.csv")
            self.assertEqual(status, 200)
            self.assertEqual(list(csv.reader(io.StringIO(raw))), [HEADER])

            # Lead5376 3, Dana5376 2, Mona5376 1, by hand above.
            day.store.exclude_item(item_id, "reason5376", "Lead5376")
            day.store.unexclude_item(item_id, "Dana5376")
            day.store.exclude_item(item_id, "reason5376", "Lead5376")
            day.store.unexclude_item(item_id, "Mona5376")
            day.store.exclude_item(item_id, "reason5376", "Dana5376")
            day.store.unexclude_item(item_id, "Lead5376")

            status, sheet = day.get(f"/item/{item_id}/history/print")
            self.assertEqual(status, 200)
            self.assertIn("Events 6", sheet)
            self.assertIn("Median task events per actor: 2.00", sheet)
            status, raw = day.get(f"/item/{item_id}/history.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(rows[0], HEADER)
            self.assertEqual(len(rows), 1 + 6)
            self.assertEqual([r[12] for r in rows[1:]], ["2.00"] * 6)

            for _ in range(2):
                day.store.exclude_item(item_id, "reason5376", "Delta5376")
                day.store.unexclude_item(item_id, "Delta5376")

            status, sheet = day.get(f"/item/{item_id}/history/print")
            self.assertEqual(status, 200)
            self.assertIn("Events 10", sheet)
            self.assertIn("Median task events per actor: 2.50", sheet)
            status, raw = day.get(f"/item/{item_id}/history.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(rows[0], HEADER)
            self.assertEqual(len(rows), 1 + 10)
            self.assertEqual([r[12] for r in rows[1:]], ["2.50"] * 10)
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
