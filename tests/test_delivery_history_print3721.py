"""Printable delivery history sheet and CSV for one batch.

Hand-calculated first (build_main: 6 tasks, finals positive 2 /
negative 3 / neutral 1, four formats delivered as version 1):
correcting task 3 negative -> positive by "=Lead <3721>" freezes
version 2 beside version 1 with the same four formats. So the
register carries versions 2 (current 1, superseded 1) and
deliveries 8, every file delivered 6 and excluded 0 — counts per
file, never added across formats. The companion batch was
delivered once as CSV: versions 1, deliveries 1. A batch never
delivered: versions 0 and deliveries 0 named empty, header-only
CSV. Both read the same list_delivery_versions / list_deliveries
rows as the Deliver screen; the plan sheet prints the plan before
a delivery and the delivery note one version, not this register.
"""

import csv
import io
import unittest

from labelward import exporters
from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay
from tests.test_final_correction import ann, build_main

LABELS = ["positive", "negative", "neutral"]


class DeliveryHistoryPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.main, self.companion, self.by_id, _v1 = build_main(self.store)
        exporters.correct_final(
            self.store,
            self.by_id["3"]["id"],
            ann("positive"),
            "Refund <landed> confirmed.",
            "Promise did land.",
            "=Lead <3721>",
        )
        result = parse_csv("id,text\ne-1,one\n", LABELS)
        self.assertFalse(result["errors"])
        empty_id, _ = self.store.create_batch_from_import(
            "Never delivered", "classification", LABELS, "csv", result
        )
        assert isinstance(empty_id, int)
        self.empty = empty_id

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_delivery_history_same_rows_as_screen(self) -> None:
        day = self.day
        # The screen already matches the worked example.
        versions = self.store.list_delivery_versions(self.main)
        deliveries = self.store.list_deliveries(self.main)
        self.assertEqual(len(versions), 2)
        self.assertEqual(len(deliveries), 8)
        self.assertTrue(
            all(
                d["delivered_count"] == 6 and d["excluded_count"] == 0
                for d in deliveries
            )
        )

        status, page = day.get(f"/batch/{self.main}/deliver")
        self.assertEqual(status, 200)
        self.assertIn("Delivery versions", page)
        self.assertIn(f"/batch/{self.main}/deliveries/print", page)
        self.assertIn(f"/batch/{self.main}/deliveries.csv", page)

        status, sheet = day.get(f"/batch/{self.main}/deliveries/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable delivery history", sheet)
        for text in (
            "Correction main",
            "Versions 2",
            "current 1",
            "superseded 1",
            "Deliveries 8",
            "never added across formats",
            "=Lead &lt;3721&gt;",
        ):
            self.assertIn(text, sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by / date", sheet)
        self.assertIn("Reviewed by / date", sheet)

        status, raw = day.get(f"/batch/{self.main}/deliveries.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 9)
        header = rows[0]
        for column in (
            "batch",
            "delivery_id",
            "version_no",
            "version_status",
            "format",
            "filename",
            "delivered_count",
            "excluded_count",
            "sha256",
            "created_by",
        ):
            self.assertIn(column, header)
        by_version: dict[str, int] = {}
        for row in rows[1:]:
            record = dict(zip(header, row, strict=True))
            by_version[record["version_no"]] = (
                by_version.get(record["version_no"], 0) + 1
            )
            self.assertEqual(record["delivered_count"], "6")
            self.assertEqual(record["excluded_count"], "0")
            self.assertEqual(len(record["sha256"]), 64)
        self.assertEqual(by_version, {"1": 4, "2": 4})
        statuses = {
            dict(zip(header, row, strict=True))["version_status"] for row in rows[1:]
        }
        self.assertEqual(statuses, {"current", "superseded"})
        self.assertIn("'=Lead <3721>", raw)

    def test_companion_empty_and_unknown(self) -> None:
        day = self.day
        status, sheet = day.get(f"/batch/{self.companion}/deliveries/print")
        self.assertEqual(status, 200)
        self.assertIn("Versions 1", sheet)
        self.assertIn("Deliveries 1", sheet)
        status, raw = day.get(f"/batch/{self.companion}/deliveries.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(list(csv.reader(io.StringIO(raw)))), 2)

        status, sheet = day.get(f"/batch/{self.empty}/deliveries/print")
        self.assertEqual(status, 200)
        self.assertIn("Versions 0", sheet)
        self.assertIn("Deliveries 0", sheet)
        self.assertIn("No delivery versions yet.", sheet)
        self.assertIn("No deliveries yet.", sheet)
        status, raw = day.get(f"/batch/{self.empty}/deliveries.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(list(csv.reader(io.StringIO(raw)))), 1)

        for path in ("/batch/999999/deliveries/print", "/batch/999999/deliveries.csv"):
            status, _body = day.get(path)
            self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
