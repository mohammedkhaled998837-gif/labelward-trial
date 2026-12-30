"""Median delivered tasks per delivered file on the delivery note.

Hand-calculated first: 3 tasks. Finish 1 (both labelers agree
positive), deliver CSV excluding unfinished: file delivered 1.
Finish a second, deliver Label Studio excluding unfinished:
file delivered 2. Finish the third, deliver report: file
delivered 3. Per-file counts 3/1/2 as a set, sorted 1/2/3,
median 2.00 on screen and print, and the last CSV column of
every one of the 3 rows. A batch with no delivery: undefined
on screen and print, CSV header only ending in the new column,
never 0. Unit: counts 1/2 -> Fraction 3/2 (1.50); no counts
-> None.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.delivery_print import median_delivered_tasks_per_file
from labelward.exporters import make_delivery
from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class DeliveryMedian5571Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\nt-1,one\nt-2,two\nt-3,three\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "median5571-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        self.labelers = []
        for name in ("First5571", "Second5571"):
            labeler, _ = self.store.add_labeler(name)
            self.labelers.append(labeler["id"])
        self.store.assign_batch(batch_id, self.labelers, 3)

    def tearDown(self) -> None:
        self.day.close()

    def finish(self, external_id: str) -> None:
        item = next(
            row
            for row in self.store.list_items(self.batch_id)
            if row["external_id"] == external_id
        )
        for labeler_id in self.labelers:
            assignment = next(
                row
                for row in self.store.assignments_for_labeler(labeler_id)
                if row["item_id"] == item["id"]
            )
            self.store.submit(
                assignment["id"],
                [{"label": "positive", "bbox": None, "coord": None}],
            )

    def test_median_delivered_tasks_per_file_hand_calculated(self) -> None:
        store, day, batch_id = self.store, self.day, self.batch_id

        status, page = day.get(f"/batch/{batch_id}/delivery-print")
        self.assertEqual(status, 200)
        self.assertIn("Median delivered tasks per delivered file: undefined", page)
        status, raw = day.get(f"/batch/{batch_id}/delivery-print.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][-1], "median_delivered_tasks_per_file")

        self.finish("t-1")
        make_delivery(
            store, batch_id, "csv", exclude_unfinished=True, created_by="Lead"
        )
        self.finish("t-2")
        make_delivery(
            store,
            batch_id,
            "label_studio",
            exclude_unfinished=True,
            created_by="Lead",
        )
        self.finish("t-3")
        make_delivery(store, batch_id, "report", created_by="Lead")

        report = store.delivery_print(batch_id)
        counts = sorted(
            note_file["delivered_count"]
            for row in report["rows"]
            for note_file in row["files"]
        )
        self.assertEqual(counts, [1, 2, 3])

        status, page = day.get(f"/batch/{batch_id}/delivery-print")
        self.assertEqual(status, 200)
        self.assertEqual(
            page.count("Median delivered tasks per delivered file: 2.00"), 2
        )
        status, raw = day.get(f"/batch/{batch_id}/delivery-print.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[0][-1], "median_delivered_tasks_per_file")
        self.assertEqual([row[-1] for row in rows[1:]], ["2.00", "2.00", "2.00"])

    def test_median_unit_exact_fraction(self) -> None:
        self.assertEqual(median_delivered_tasks_per_file([3, 1, 2]), Fraction(2))
        self.assertEqual(median_delivered_tasks_per_file([1, 2]), Fraction(3, 2))
        self.assertIsNone(median_delivered_tasks_per_file([]))


if __name__ == "__main__":
    unittest.main()
