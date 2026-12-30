"""Printable delivery note per frozen delivery version.

Hand-calculated first: 4 tasks, both labelers agree positive on
all 4. Deliver CSV (note "=Week one", by Lead, 2027-01-15) and
Label Studio JSON: version 1 with 2 files, each delivered 4 /
excluded 0. Correcting t-1's final to negative freezes the missing
baseline formats (report, report_json) into v1 beside csv and
label_studio, and writes the same 4 formats as v2: versions 2,
files 8, current version 2, v1 superseded (4 files), v2 current
(4 files), every file still delivered 4 / excluded 0. Counts are
per file, never summed across formats. The CSV export is a header
plus one row per file (8), with the note cell formula-escaped.
An undelivered batch prints versions 0 / files 0 / current None.
"""

import csv
import io
import unittest

from labelward.exporters import correct_final, make_delivery
from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class DeliveryPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\nt-1,one\nt-2,two\nt-3,three\nt-4,four\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "print-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id

    def tearDown(self) -> None:
        self.day.close()

    def finish_all(self) -> None:
        store, batch_id = self.store, self.batch_id
        first, _ = store.add_labeler("First")
        second, _ = store.add_labeler("Second")
        store.assign_batch(batch_id, [first["id"], second["id"]], 4)
        for labeler in (first, second):
            for assignment in store.assignments_for_labeler(labeler["id"]):
                if assignment["batch_id"] == batch_id:
                    store.submit(
                        assignment["id"],
                        [{"label": "positive", "bbox": None, "coord": None}],
                    )

    def test_print_note_per_version_hand_calculated(self) -> None:
        store, day, batch_id = self.store, self.day, self.batch_id
        empty = store.delivery_print(batch_id)
        self.assertEqual((empty["versions"], empty["files"]), (0, 0))
        self.assertIsNone(empty["current_version_no"])
        status, page = day.get(f"/batch/{batch_id}/delivery-print")
        self.assertEqual(status, 200)
        self.assertIn("No delivery yet", page)

        self.finish_all()
        make_delivery(
            store,
            batch_id,
            "csv",
            note="=Week one",
            created_by="Lead",
            recorded_date="2027-01-15",
        )
        make_delivery(store, batch_id, "label_studio", created_by="Lead")
        report = store.delivery_print(batch_id)
        self.assertEqual((report["versions"], report["files"]), (1, 2))
        self.assertEqual(report["current_version_no"], 1)
        only = report["rows"][0]
        self.assertEqual((only["version_no"], only["status"]), (1, "current"))
        self.assertEqual(
            sorted(f["format"] for f in only["files"]), ["csv", "label_studio"]
        )
        for note_file in only["files"]:
            self.assertEqual(
                (note_file["delivered_count"], note_file["excluded_count"]),
                (4, 0),
            )
            self.assertEqual(len(note_file["sha256"]), 64)

        item = next(
            row for row in store.list_items(batch_id) if row["external_id"] == "t-1"
        )
        correct_final(
            store,
            item["id"],
            [{"label": "negative", "bbox": None, "coord": None}],
            "client confirmed t-1 is negative",
            "final corrected",
            "Lead",
        )
        report = store.delivery_print(batch_id)
        self.assertEqual((report["versions"], report["files"]), (2, 8))
        self.assertEqual(report["current_version_no"], 2)
        first_row, second_row = report["rows"]
        self.assertEqual(
            (first_row["version_no"], first_row["status"]), (1, "superseded")
        )
        self.assertEqual(
            (second_row["version_no"], second_row["status"]), (2, "current")
        )
        self.assertEqual(len(first_row["files"]), 4)
        self.assertEqual(len(second_row["files"]), 4)
        for row in report["rows"]:
            for note_file in row["files"]:
                self.assertEqual(
                    (note_file["delivered_count"], note_file["excluded_count"]),
                    (4, 0),
                )

        status, page = day.get(f"/batch/{batch_id}/delivery-print")
        self.assertEqual(status, 200)
        self.assertIn("Delivery note", page)
        self.assertIn("Version 1", page)
        self.assertIn("Version 2", page)
        self.assertIn("superseded", page)
        self.assertIn("Received by", page)
        self.assertIn("@media print", page)
        for note_file in second_row["files"]:
            self.assertIn(note_file["sha256"], page)
            self.assertIn(note_file["filename"], page)

        status, raw = day.get(f"/batch/{batch_id}/delivery-print.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 9)
        self.assertEqual(rows[0][0], "version_no")
        notes = [row[rows[0].index("note")] for row in rows[1:]]
        self.assertIn("'=Week one", notes)

        status, _page = day.get("/batch/999999/delivery-print")
        self.assertEqual(status, 404)
        status, raw = day.get("/batch/999999/delivery-print.csv")
        self.assertEqual(status, 400)
        self.assertIn("batch 999999 not found", raw)


if __name__ == "__main__":
    unittest.main()
