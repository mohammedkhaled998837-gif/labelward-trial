"""Printable delivery register across batches and CSV.

Hand-calculated first (build_main: 6 tasks, finals positive 2 /
negative 3 / neutral 1, four formats delivered as version 1):
correcting task 3 negative -> positive by "=Lead <4046>" freezes
version 2 beside version 1 with the same four formats, so the main
batch carries versions 2 (current 1, superseded 1) and deliveries
8, every file delivered 6 and excluded 0. The companion batch was
delivered once as CSV: versions 1, deliveries 1. A batch never
delivered adds nothing. The all-batch register therefore carries
Versions 3 and Deliveries 9, CSV header + 9, counts per file and
never added across formats. The per-batch delivery history sheet
covers one batch each; this register is every frozen version and
file handed out, newest version first. An empty register prints
Versions 0 and Deliveries 0 named, header-only CSV.
"""

import csv
import io
import unittest

from labelward import exporters
from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay
from tests.test_final_correction import ann, build_main

LABELS = ["positive", "negative", "neutral"]


class AllDeliveriesPrint4046Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.main, self.companion, self.by_id, _v1 = build_main(self.store)
        exporters.correct_final(
            self.store,
            self.by_id["3"]["id"],
            ann("positive"),
            "Refund <4046> landed.",
            "Promise did land.",
            "=Lead <4046>",
        )
        result = parse_csv("id,text\ne-1,one\n", LABELS)
        self.assertFalse(result["errors"])
        empty_id, _ = self.store.create_batch_from_import(
            "Never delivered 4046", "classification", LABELS, "csv", result
        )
        assert isinstance(empty_id, int)
        self.empty = empty_id

    def tearDown(self) -> None:
        self.day.close()

    def test_all_batch_delivery_register(self) -> None:
        day = self.day
        # The per-batch screens already match the worked example.
        self.assertEqual(len(self.store.list_delivery_versions(self.main)), 2)
        self.assertEqual(len(self.store.list_deliveries(self.main)), 8)
        self.assertEqual(len(self.store.list_delivery_versions(self.companion)), 1)
        self.assertEqual(len(self.store.list_deliveries(self.companion)), 1)
        self.assertEqual(len(self.store.list_delivery_versions(self.empty)), 0)

        status, page = day.get(f"/batch/{self.main}/deliver")
        self.assertEqual(status, 200)
        self.assertIn("/all-deliveries/print", page)
        self.assertIn("/all-deliveries.csv", page)

        status, sheet = day.get("/all-deliveries/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable deliveries across batches", sheet)
        for text in (
            "Versions 3",
            "Deliveries 9",
            "current 2",
            "superseded 1",
            "Correction main",
            "Correction companion",
            "never added across formats",
            "=Lead &lt;4046&gt;",
        ):
            self.assertIn(text, sheet)
        # Newest version first: the correction version row precedes
        # the companion's only version row in the versions table.
        self.assertLess(
            sheet.index("Correction of task 3: Promise did land."),
            sheet.index("Correction companion"),
        )
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by / date", sheet)
        self.assertIn("Reviewed by / date", sheet)

        status, raw = day.get("/all-deliveries.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 10)
        header = rows[0]
        for column in (
            "batch",
            "delivery_id",
            "version_no",
            "version_kind",
            "version_status",
            "version_reason",
            "format",
            "filename",
            "delivered_count",
            "excluded_count",
            "sha256",
            "created_by",
        ):
            self.assertIn(column, header)
        records = [dict(zip(header, row, strict=True)) for row in rows[1:]]
        batches = {record["batch"] for record in records}
        self.assertEqual(len(batches), 2)
        main_rows = [r for r in records if r["delivered_count"] == "6"]
        self.assertEqual(len(main_rows), 8)
        self.assertTrue(all(r["excluded_count"] == "0" for r in main_rows))
        self.assertTrue(all(len(r["sha256"]) == 64 for r in records))
        statuses = {record["version_status"] for record in records}
        self.assertEqual(statuses, {"current", "superseded"})
        self.assertIn("'=Lead <4046>", raw)

    def test_empty_register_named(self) -> None:
        day = HttpDay()
        try:
            status, sheet = day.get("/all-deliveries/print")
            self.assertEqual(status, 200)
            self.assertIn("Versions 0", sheet)
            self.assertIn("Deliveries 0", sheet)
            self.assertIn("No delivery versions yet.", sheet)
            self.assertIn("No deliveries yet.", sheet)
            self.assertNotIn("<form", sheet)
            status, raw = day.get("/all-deliveries.csv")
            self.assertEqual(status, 200)
            self.assertEqual(len(list(csv.reader(io.StringIO(raw)))), 1)
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
