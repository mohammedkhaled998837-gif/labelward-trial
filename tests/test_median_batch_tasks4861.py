"""Median standing batch tasks beside the batch list.

Hand-calculated first: standing batches with 3, 2 and 10 tasks,
plus an archived batch with 100 tasks outside the median. Sorted
standing counts 2, 3, 10, so the median is 3.00 tasks on the home
screen, the printable batches sheet, and every Batches CSV row
(`median_tasks`). Adding a standing batch with 4 tasks gives
sorted 2, 3, 4, 10 and median (3+4)/2 = 3.50. With no standing
batch the median is undefined, never 0, and the CSV cell is empty.
Median definition: NIST/SEMATECH e-Handbook 1.3.5.1.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def add_batch(day: HttpDay, name: str, count: int) -> int:
    lines = ["id,text"] + [f"{name}-{i},message {i}" for i in range(count)]
    result = parse_csv("\n".join(lines) + "\n", LABELS)
    assert not result["errors"]
    batch_id, _ = day.store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    assert isinstance(batch_id, int)
    return batch_id


class MedianBatchTasksTest(unittest.TestCase):
    def test_median_standing_batch_tasks(self) -> None:
        day = HttpDay()
        try:
            add_batch(day, "Alpha4861", 3)
            add_batch(day, "Beta4861", 2)
            add_batch(day, "Gamma4861", 10)
            archived = add_batch(day, "Old4861", 100)
            for item in day.store.list_items(archived):
                day.store.exclude_item(item["id"], "duplicate", "QA lead")
            day.store.archive_batch(archived, "QA lead", "client done")
            status, page = day.get("/")
            self.assertEqual(status, 200)
            self.assertIn("Median standing batch tasks: 3.00", page)
            status, sheet = day.get("/batches/print")
            self.assertEqual(status, 200)
            self.assertIn("Median standing batch tasks 3.00", sheet)
            status, raw = day.get("/batches.csv")
            self.assertEqual(status, 200)
            rows = list(csv.DictReader(io.StringIO(raw)))
            self.assertEqual(len(rows), 4)
            self.assertEqual({row["median_tasks"] for row in rows}, {"3.00"})
            add_batch(day, "Delta4861", 4)
            status, page = day.get("/")
            self.assertEqual(status, 200)
            self.assertIn("Median standing batch tasks: 3.50", page)
            status, raw = day.get("/batches.csv")
            self.assertEqual(status, 200)
            rows = list(csv.DictReader(io.StringIO(raw)))
            self.assertEqual({row["median_tasks"] for row in rows}, {"3.50"})
        finally:
            day.close()

    def test_no_standing_batch_undefined(self) -> None:
        day = HttpDay()
        try:
            status, page = day.get("/")
            self.assertEqual(status, 200)
            self.assertIn("Median standing batch tasks: undefined", page)
            archived = add_batch(day, "Only4861", 7)
            for item in day.store.list_items(archived):
                day.store.exclude_item(item["id"], "duplicate", "QA lead")
            day.store.archive_batch(archived, "QA lead", "client done")
            status, raw = day.get("/batches.csv")
            self.assertEqual(status, 200)
            rows = list(csv.DictReader(io.StringIO(raw)))
            self.assertEqual([row["median_tasks"] for row in rows], [""])
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
