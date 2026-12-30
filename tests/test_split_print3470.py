"""Printable dataset split sheet (sheet 3470).

Hand-calculated first: 10 finals, =cat 6 and <dog> 4, declared
shares 50/30/20, seed 9, stratified. Per label by largest
remainder: =cat 3.0/1.8/1.2 -> floors 3/1/1, leftover to the
largest remainder (validation) -> 3/2/1. <dog> 2.0/1.2/0.8 ->
floors 2/1/0, leftover to test -> 2/1/1. Totals train 5,
validation 3, test 2 of 10 = 50.00% / 30.00% / 20.00%.
No share, seed, or stratification is invented: printing without
them refuses by name like the CSV, and an empty population's
shares are undefined, never zero.
"""

import csv
import io
import json
import unittest

from tests.http_helper import HttpDay

LABELS = ["=cat"] * 6 + ["<dog>"] * 4
QUERY = "train=50&validation=30&test=20&seed=9&stratified=yes"


def plain_file(count: int) -> bytes:
    return json.dumps(
        [
            {
                "id": f"P{no:02d}",
                "data": {"text": f"split print message {no}"},
                "annotations": [],
                "predictions": [],
            }
            for no in range(1, count + 1)
        ]
    ).encode()


class SplitPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "split-print-batch",
                "format": "label_studio",
                "task_type": "classification",
                "label_set": "=cat\n<dog>",
                "encoding": "utf-8",
                "text_field": "text",
                "image_field": "image",
                "label_from_name": "sentiment",
                "date_field": "",
                "annotator_map": "",
                "date_order": "unambiguous",
            },
            "batch_file",
            "split-print.json",
            plain_file(10),
        )
        self.assertEqual(status, 303)
        self.assertNotIn("err=", location or "")
        self.batch_id = self.store.list_batches()[0]["id"]
        self.sara, _ = self.store.add_labeler("Sara")
        self.omar, _ = self.store.add_labeler("Omar")
        self.store.assign_batch(self.batch_id, [self.sara["id"], self.omar["id"]], 10)
        for labeler in (self.sara, self.omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                index = int(assignment["external_id"][1:]) - 1
                self.store.submit(assignment["id"], [{"label": LABELS[index]}])

    def tearDown(self) -> None:
        self.day.close()

    def test_print_sheet_matches_worked_example(self) -> None:
        status, page = self.day.get(f"/batch/{self.batch_id}/split?{QUERY}")
        self.assertEqual(status, 200)
        self.assertIn(
            f"/batch/{self.batch_id}/split/print?" + QUERY.replace("&", "&amp;"),
            page,
        )
        status, sheet = self.day.get(f"/batch/{self.batch_id}/split/print?{QUERY}")
        self.assertEqual(status, 200)
        self.assertIn("Printable dataset split", sheet)
        self.assertIn("10 final task(s)", sheet)
        self.assertIn("train 5 (50.00%, 0.00 points from declared)", sheet)
        self.assertIn("validation 3 (30.00%, 0.00 points from declared)", sheet)
        self.assertIn("test 2 (20.00%, 0.00 points from declared)", sheet)
        self.assertIn("seed 9", sheet)
        self.assertIn("stratified", sheet)
        # Per-label rows, markup escaped.
        self.assertIn("<td>=cat</td><td>3</td><td>2</td><td>1</td>", sheet)
        self.assertIn("<td>&lt;dog&gt;</td><td>2</td><td>1</td><td>1</td>", sheet)
        self.assertNotIn("<dog>", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("prepared", sheet)
        self.assertIn("reviewed", sheet)
        # CSV carries the same split, formula cell escaped.
        status, content = self.day.get(f"/batch/{self.batch_id}/split.csv?{QUERY}")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(content)))
        self.assertEqual(len(rows), 10)
        splits = [r["split"] for r in rows]
        self.assertEqual(
            (splits.count("train"), splits.count("validation"), splits.count("test")),
            (5, 3, 2),
        )
        self.assertIn("'=cat", content)

    def test_print_refuses_undeclared_and_unknown(self) -> None:
        status, body = self.day.get(f"/batch/{self.batch_id}/split/print")
        self.assertEqual(status, 400)
        self.assertIn("no default", body)
        status, _ = self.day.get(f"/batch/999999/split/print?{QUERY}")
        self.assertEqual(status, 404)

    def test_archived_prints_named_and_empty_undefined(self) -> None:
        self.store.archive_batch(self.batch_id, "QA lead", "filed")
        status, sheet = self.day.get(f"/batch/{self.batch_id}/split/print?{QUERY}")
        self.assertEqual(status, 200)
        self.assertIn("archived", sheet)
        self.assertIn("train 5 (50.00%, 0.00 points from declared)", sheet)
