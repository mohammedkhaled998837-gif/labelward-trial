"""Median excluded tasks per batch in the month batches register.

Hand-calculated first: Alpha5374 excludes 3 of its 4 tasks,
Beta5374 excludes 1 of 2, Gamma5374 excludes 2 of 3, and
Quiet5374 excludes none of its 1 task, so the batch excluded
counts are 3, 1, 2, 0, sorted 0/1/2/3, and the median is
(1 + 2) / 2 = 1.50 beside Batches 4 and excluded 6 in total,
on the printable month batches sheet and every CSV row (last
column). Adding Delta5374 excluding 4 of 5 makes the counts
0/1/2/3/4 and the median 2.00 beside Batches 5 and excluded
10. A batch holding no excluded task counts its recorded
zero; a period with no batch is undefined, never 0, and its
CSV is the header only. No typical excluded count is set.
Median definition: NIST/SEMATECH e-Handbook 1.3.5.1.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.importers import parse_csv
from labelward.pages.month_batches_print import (
    median_month_excluded_per_batch,
)
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]
PERIOD = "start=2000-01-01&end=2100-01-01"
HEADER = [
    "start",
    "end",
    "batch",
    "type",
    "imported",
    "delivered",
    "ready",
    "excluded",
    "unlabeled",
    "finals",
    "delivery_versions",
    "send_backs_sent",
    "send_backs_reworked",
    "send_backs_open",
    "median_batch_unlabeled",
    "median_month_excluded_per_batch",
]


class MonthExcludedMedianBatch5374Test(unittest.TestCase):
    def test_median_unit_counts(self) -> None:
        self.assertEqual(median_month_excluded_per_batch([3, 1, 2, 0]), Fraction(3, 2))
        self.assertEqual(median_month_excluded_per_batch([0, 1, 2, 3, 4]), Fraction(2))
        self.assertEqual(median_month_excluded_per_batch([7]), Fraction(7))
        self.assertIsNone(median_month_excluded_per_batch([]))

    def test_median_beside_month_batches_print_and_csv(self) -> None:
        day = HttpDay()
        try:
            store = day.store

            def batch(name: str, tasks: int, excluded: int) -> None:
                text = "id,text\n" + "".join(
                    f"t-{n},task {n}\n" for n in range(1, tasks + 1)
                )
                result = parse_csv(text, LABELS)
                self.assertEqual(result["errors"], [])
                batch_id, _ = store.create_batch_from_import(
                    name,
                    "classification",
                    LABELS,
                    "csv",
                    result,
                    project_answer="none",
                    project_actor="Lead5374",
                )
                self.assertIsNotNone(batch_id)
                assert batch_id is not None
                items = sorted(
                    store.list_items(batch_id),
                    key=lambda item: item["external_id"],
                )
                for item in items[:excluded]:
                    item_id = item["id"]
                    assert item_id is not None
                    store.exclude_item(item_id, "out of scope", "Lead5374")

            batch("Alpha5374", 4, 3)
            batch("Beta5374", 2, 1)
            batch("Gamma5374", 3, 2)
            batch("Quiet5374", 1, 0)

            status, sheet = day.get(f"/month/batches/print?{PERIOD}")
            self.assertEqual(status, 200)
            self.assertIn("Batches 4", sheet)
            self.assertIn("Median excluded per batch: 1.50", sheet)
            self.assertIn("excluded 6", sheet)

            status, raw = day.get(f"/month/batches.csv?{PERIOD}")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(rows[0], HEADER)
            self.assertEqual(len(rows), 1 + 4)
            self.assertEqual([row[-1] for row in rows[1:]], ["1.50"] * 4)
            by_name = {row[2]: row for row in rows[1:]}
            self.assertEqual(by_name["Alpha5374"][HEADER.index("excluded")], "3")
            self.assertEqual(by_name["Beta5374"][HEADER.index("excluded")], "1")
            self.assertEqual(by_name["Gamma5374"][HEADER.index("excluded")], "2")
            self.assertEqual(by_name["Quiet5374"][HEADER.index("excluded")], "0")

            batch("Delta5374", 5, 4)
            status, sheet = day.get(f"/month/batches/print?{PERIOD}")
            self.assertEqual(status, 200)
            self.assertIn("Batches 5", sheet)
            self.assertIn("Median excluded per batch: 2.00", sheet)
            self.assertIn("excluded 10", sheet)
            status, raw = day.get(f"/month/batches.csv?{PERIOD}")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(rows[0], HEADER)
            self.assertEqual(len(rows), 1 + 5)
            self.assertEqual([row[-1] for row in rows[1:]], ["2.00"] * 5)

            empty = "start=1990-01-01&end=1990-12-31"
            status, sheet = day.get(f"/month/batches/print?{empty}")
            self.assertEqual(status, 200)
            self.assertIn("Batches 0", sheet)
            self.assertIn("Median excluded per batch: undefined", sheet)
            status, raw = day.get(f"/month/batches.csv?{empty}")
            self.assertEqual(status, 200)
            self.assertEqual(list(csv.reader(io.StringIO(raw))), [HEADER])
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
