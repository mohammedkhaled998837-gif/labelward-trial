"""Printable event log across batches.

Hand-calculated first: batch creation records no event. Alpha4064
task t-1 excluded by "=Lead <4064>" why "=duplicate <4064>",
brought back by Mona4064; Beta4064 task t-2 excluded by Dana4064
why "broken source". Register: Events 3 = task_excluded 2 +
task_unexcluded 1, newest first Dana/Mona/Lead, batches
Beta/Alpha/Alpha, tasks t-2/t-1/t-1, CSV header + 3 with formula
cells escaped. Empty: Events 0 named, CSV header only. Both read
the same events rows the per-batch event log sheet reads.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral"]


class AllEvents4064Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def _batch(self, name: str) -> int:
        result = parse_csv("id,text\nt-1,one\nt-2,two\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        return batch_id

    def _item(self, batch_id: int, external_id: str) -> int:
        for item in self.store.list_items(batch_id):
            if item["external_id"] == external_id:
                return int(item["id"])
        raise AssertionError(external_id)

    def test_register_newest_first_and_empty(self) -> None:
        day = self.day
        status, sheet = day.get("/all-events/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable event log across batches", sheet)
        self.assertIn("Events 0", sheet)
        self.assertIn("No event has been recorded", sheet)
        status, raw = day.get("/all-events.csv")
        self.assertEqual(status, 200)
        self.assertEqual(
            list(csv.reader(io.StringIO(raw))),
            [
                [
                    "batch",
                    "task",
                    "kind",
                    "detail",
                    "by",
                    "when",
                    "median_events_per_actor",
                    "median_events_per_batch",
                ]
            ],
        )

        alpha = self._batch("Alpha4064")
        beta = self._batch("Beta4064")
        self.store.exclude_item(
            self._item(alpha, "t-1"), "=duplicate <4064>", "=Lead <4064>"
        )
        self.store.unexclude_item(self._item(alpha, "t-1"), "Mona4064")
        self.store.exclude_item(self._item(beta, "t-2"), "broken source", "Dana4064")

        status, page = day.get(f"/batch/{alpha}")
        self.assertEqual(status, 200)
        self.assertIn("/all-events/print", page)
        self.assertIn("/all-events.csv", page)

        status, sheet = day.get("/all-events/print")
        self.assertEqual(status, 200)
        self.assertIn("Events 3", sheet)
        self.assertIn("task_excluded 2", sheet)
        self.assertIn("task_unexcluded 1", sheet)
        self.assertIn("Beta4064", sheet)
        self.assertIn("Alpha4064", sheet)
        self.assertIn("=duplicate &lt;4064&gt;", sheet)
        self.assertIn("=Lead &lt;4064&gt;", sheet)
        order = ["Dana4064", "Mona4064", "=Lead &lt;4064&gt;"]
        positions = [sheet.index(name) for name in order]
        self.assertEqual(positions, sorted(positions))
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)

        status, raw = day.get("/all-events.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            [
                "batch",
                "task",
                "kind",
                "detail",
                "by",
                "when",
                "median_events_per_actor",
                "median_events_per_batch",
            ],
        )
        self.assertEqual(len(rows), 1 + 3)
        # Three named actors with one recorded event each: sorted
        # 1/1/1, median 1.00 on every row.
        self.assertEqual([r[6] for r in rows[1:]], ["1.00"] * 3)
        # Alpha4064 carries 2 events, Beta4064 1: sorted 1/2,
        # median (1+2)/2 = 1.50 on every row.
        self.assertEqual([r[7] for r in rows[1:]], ["1.50"] * 3)
        self.assertEqual(
            [r[0] for r in rows[1:]],
            ["Beta4064", "Alpha4064", "Alpha4064"],
        )
        self.assertEqual([r[1] for r in rows[1:]], ["t-2", "t-1", "t-1"])
        self.assertEqual(
            [r[2] for r in rows[1:]],
            ["task_excluded", "task_unexcluded", "task_excluded"],
        )
        self.assertEqual(rows[3][3], "task t-1 — =duplicate <4064>")
        self.assertEqual(rows[3][4], "'=Lead <4064>")


if __name__ == "__main__":
    unittest.main()
