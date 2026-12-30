"""Median entered overlap per standing batch beside the batch list.

Hand-calculated first: standing batches whose lead entered overlap
(double-labeled task count) 3, 1 and 2, one standing batch with no
overlap recorded yet, and an archived batch with entered overlap 9
outside the median. Sorted recorded standing counts 1, 2, 3, so the
median is 2.00 tasks on the home screen, the printable batches
sheet, and every Batches CSV row (`median_overlap_per_standing_batch`,
last column). Adding a standing batch with entered overlap 4 gives
sorted 1, 2, 3, 4 and median (2+3)/2 = 2.50. Adding a standing
batch whose lead entered overlap 0 counts its recorded zero:
sorted 0, 1, 2, 3, 4 and median 2.00. With no standing batch
carrying a recorded overlap the median is undefined, never 0, and
the CSV cell is empty. No typical overlap count is imposed; the
overlap itself stays the lead's own entered choice. Median
definition: NIST/SEMATECH e-Handbook 1.3.5.1.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def add_batch(day: HttpDay, name: str, count: int = 10) -> int:
    lines = ["id,text"] + [f"{name}-{i},message {i}" for i in range(count)]
    result = parse_csv("\n".join(lines) + "\n", LABELS)
    assert not result["errors"]
    batch_id, _ = day.store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    assert isinstance(batch_id, int)
    return batch_id


class MedianBatchOverlapTest(unittest.TestCase):
    def test_median_entered_overlap_per_standing_batch(self) -> None:
        day = HttpDay()
        try:
            sara, _ = day.store.add_labeler("Sara5423")
            omar, _ = day.store.add_labeler("Omar5423")
            labelers = [int(sara["id"]), int(omar["id"])]
            for name, overlap in (
                ("Alpha5423", 3),
                ("Beta5423", 1),
                ("Gamma5423", 2),
            ):
                batch_id = add_batch(day, name)
                day.store.assign_batch(batch_id, labelers, overlap)
            add_batch(day, "Quiet5423")
            archived = add_batch(day, "Old5423")
            day.store.assign_batch(archived, labelers, 9)
            for item in day.store.list_items(archived):
                day.store.exclude_item(item["id"], "duplicate", "QA lead")
            day.store.archive_batch(archived, "QA lead", "client done")
            status, page = day.get("/")
            self.assertEqual(status, 200)
            self.assertIn("Median entered overlap per standing batch: 2.00", page)
            status, sheet = day.get("/batches/print")
            self.assertEqual(status, 200)
            self.assertIn("Median entered overlap per standing batch 2.00", sheet)
            status, raw = day.get("/batches.csv")
            self.assertEqual(status, 200)
            rows = list(csv.DictReader(io.StringIO(raw)))
            self.assertEqual(len(rows), 5)
            self.assertEqual(list(rows[0])[-1], "median_overlap_per_standing_batch")
            self.assertEqual(
                {row["median_overlap_per_standing_batch"] for row in rows},
                {"2.00"},
            )
            delta = add_batch(day, "Delta5423")
            day.store.assign_batch(delta, labelers, 4)
            status, page = day.get("/")
            self.assertEqual(status, 200)
            self.assertIn("Median entered overlap per standing batch: 2.50", page)
            status, raw = day.get("/batches.csv")
            self.assertEqual(status, 200)
            rows = list(csv.DictReader(io.StringIO(raw)))
            self.assertEqual(
                {row["median_overlap_per_standing_batch"] for row in rows},
                {"2.50"},
            )
            epsilon = add_batch(day, "Epsilon5423")
            day.store.assign_batch(epsilon, labelers, 0)
            status, page = day.get("/")
            self.assertEqual(status, 200)
            self.assertIn("Median entered overlap per standing batch: 2.00", page)
            status, raw = day.get("/batches.csv")
            self.assertEqual(status, 200)
            rows = list(csv.DictReader(io.StringIO(raw)))
            self.assertEqual(
                {row["median_overlap_per_standing_batch"] for row in rows},
                {"2.00"},
            )
        finally:
            day.close()

    def test_no_recorded_overlap_is_undefined(self) -> None:
        day = HttpDay()
        try:
            add_batch(day, "Quiet5423")
            status, page = day.get("/")
            self.assertEqual(status, 200)
            self.assertIn(
                "Median entered overlap per standing batch: undefined",
                page,
            )
            status, sheet = day.get("/batches/print")
            self.assertEqual(status, 200)
            self.assertIn(
                "Median entered overlap per standing batch undefined",
                sheet,
            )
            status, raw = day.get("/batches.csv")
            self.assertEqual(status, 200)
            rows = list(csv.DictReader(io.StringIO(raw)))
            self.assertEqual(
                [row["median_overlap_per_standing_batch"] for row in rows],
                [""],
            )
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
