"""Median labels per standing batch beside the batch list.

Hand-calculated first: standing batches with 2, 4 and 3 labels,
plus an archived batch with 10 labels outside the median. Sorted
standing counts 2, 3, 4, so the median is 3.00 labels on the home
screen, the printable batches sheet, and every Batches CSV row
(`median_labels`). Adding a standing batch with 6 labels gives
sorted 2, 3, 4, 6 and median (3+4)/2 = 3.50. With no standing
batch the median is undefined, never 0, and the CSV cell is empty.
Median definition: NIST/SEMATECH e-Handbook 1.3.5.1.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay


def add_batch(day: HttpDay, name: str, label_count: int) -> int:
    labels = [f"label{i}" for i in range(label_count)]
    result = parse_csv(f"id,text\n{name}-1,message\n", labels)
    assert not result["errors"]
    batch_id, _ = day.store.create_batch_from_import(
        name, "classification", labels, "csv", result
    )
    assert isinstance(batch_id, int)
    return batch_id


class MedianBatchLabelsTest(unittest.TestCase):
    def test_median_labels_per_standing_batch(self) -> None:
        day = HttpDay()
        try:
            add_batch(day, "Alpha4883", 2)
            add_batch(day, "Beta4883", 4)
            add_batch(day, "Gamma4883", 3)
            archived = add_batch(day, "Old4883", 10)
            for item in day.store.list_items(archived):
                day.store.exclude_item(item["id"], "duplicate", "QA lead")
            day.store.archive_batch(archived, "QA lead", "client done")
            status, page = day.get("/")
            self.assertEqual(status, 200)
            self.assertIn("Median labels per standing batch: 3.00", page)
            status, sheet = day.get("/batches/print")
            self.assertEqual(status, 200)
            self.assertIn("Median labels per standing batch 3.00", sheet)
            status, raw = day.get("/batches.csv")
            self.assertEqual(status, 200)
            rows = list(csv.DictReader(io.StringIO(raw)))
            self.assertEqual(len(rows), 4)
            self.assertEqual({row["median_labels"] for row in rows}, {"3.00"})
            add_batch(day, "Delta4883", 6)
            status, page = day.get("/")
            self.assertEqual(status, 200)
            self.assertIn("Median labels per standing batch: 3.50", page)
            status, raw = day.get("/batches.csv")
            self.assertEqual(status, 200)
            rows = list(csv.DictReader(io.StringIO(raw)))
            self.assertEqual({row["median_labels"] for row in rows}, {"3.50"})
        finally:
            day.close()

    def test_no_standing_batch_is_undefined(self) -> None:
        day = HttpDay()
        try:
            archived = add_batch(day, "Only4883", 5)
            for item in day.store.list_items(archived):
                day.store.exclude_item(item["id"], "duplicate", "QA lead")
            day.store.archive_batch(archived, "QA lead", "client done")
            status, page = day.get("/")
            self.assertEqual(status, 200)
            self.assertIn("Median labels per standing batch: undefined", page)
            status, raw = day.get("/batches.csv")
            self.assertEqual(status, 200)
            rows = list(csv.DictReader(io.StringIO(raw)))
            self.assertEqual([row["median_labels"] for row in rows], [""])
        finally:
            day.close()
