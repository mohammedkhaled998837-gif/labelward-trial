"""Median assignments per batch on one labeler's report.

Worked example first: Sara has 4 assignments in alpha, 2 in
beta, and 9 in gamma. Sorted per-batch counts are 2/4/9, so the
median is 4.00 assignments per batch beside 15 assignments in
total. Counts 1/2/4/9 give the even median (2 + 4) / 2 = 3.00.
A labeler with no assignments has an undefined median, never 0.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from labelward.labeler_print import labeler_report
from labelward.store_batches_assign import LabelerQueueRow
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def queue_row(batch_id: int, batch_name: str, number: int) -> LabelerQueueRow:
    return {
        "id": batch_id * 100 + number,
        "batch_id": batch_id,
        "item_id": batch_id * 100 + number,
        "labeler_id": 1,
        "kind": "primary",
        "status": "pending",
        "instruction_version_id": None,
        "created_at": "2027-01-01T00:00:00+00:00",
        "external_id": f"{batch_name}-{number}",
        "text": f"task {number}",
        "image": None,
        "batch_name": batch_name,
        "task_type": "classification",
    }


class LabelerMedianBatchTest(unittest.TestCase):
    def test_even_and_empty_median(self) -> None:
        queue = [
            queue_row(batch_id, name, number)
            for batch_id, (name, count) in enumerate(
                (("alpha", 4), ("beta", 2), ("gamma", 9), ("delta", 1)),
                start=1,
            )
            for number in range(1, count + 1)
        ]
        report = labeler_report(queue)
        self.assertEqual(report["assigned"], 16)
        self.assertEqual(report["median_assignments_per_batch"], 3.0)
        self.assertIsNone(labeler_report([])["median_assignments_per_batch"])

    def test_screen_print_and_csv_match_hand_calc(self) -> None:
        day = HttpDay()
        try:
            store = day.store
            store.add_labeler("Sara4878")
            store.add_labeler("Empty4878")
            labelers = {entry["name"]: entry["id"] for entry in store.list_labelers()}
            sara = labelers["Sara4878"]
            empty = labelers["Empty4878"]
            for name, count in (("alpha4878", 4), ("beta4878", 2), ("gamma4878", 9)):
                rows = "".join(f"{name}-{i},task {i}\n" for i in range(count))
                result = parse_csv("id,text\n" + rows, LABELS)
                self.assertFalse(result["errors"])
                batch_id, _ = store.create_batch_from_import(
                    name, "classification", LABELS, "csv", result
                )
                assert batch_id is not None
                store.assign_batch(batch_id, [sara], 0)

            status, queue_page = day.get(f"/labeler/{sara}")
            self.assertEqual(status, 200)
            queue_text = " ".join(queue_page.split())
            self.assertIn("Assignments 15 across 3 batches", queue_text)
            self.assertIn("Median assignments per batch: 4.00", queue_text)
            self.assertIn("NIST/SEMATECH", queue_page)

            status, print_page = day.get(f"/labeler/{sara}/print")
            self.assertEqual(status, 200)
            self.assertIn(
                "<td>Median assignments per batch</td><td>4.00</td>",
                print_page,
            )
            self.assertIn("NIST/SEMATECH", print_page)

            status, raw, _ = day.request("GET", f"/labeler/{sara}/print.csv")
            self.assertEqual(status, 200)
            csv_rows = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
            self.assertEqual(csv_rows[0][-1], "median_assignments_per_batch")
            self.assertEqual([row[-1] for row in csv_rows[1:]], ["4.00"] * 4)

            status, empty_page = day.get(f"/labeler/{empty}")
            self.assertEqual(status, 200)
            self.assertIn("Median assignments per batch: undefined", empty_page)
            status, empty_print = day.get(f"/labeler/{empty}/print")
            self.assertEqual(status, 200)
            self.assertIn(
                "<td>Median assignments per batch</td><td>undefined</td>",
                empty_print,
            )
            status, raw, _ = day.request("GET", f"/labeler/{empty}/print.csv")
            self.assertEqual(status, 200)
            empty_rows = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
            self.assertEqual(empty_rows[1][-1], "")
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
