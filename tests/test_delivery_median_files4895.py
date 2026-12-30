"""Median files per delivery version beside the delivery versions.

Hand-calculated first: the companion batch is delivered once as
CSV; correcting a final freezes the baseline set (CSV, report,
report JSON = 3 files) into version 1 and the same 3 into
version 2. Delivering Label Studio JSON joins version 2, so the
per-version file counts are 3 and 4 and the median is
(3 + 4) / 2 = 3.50 files per version on the Deliver screen, the
printable delivery history, and every delivery-history CSV row
(`median_files_per_version`). Correcting the other final freezes
version 3 with the same 4 formats: counts 3/4/4, median 4.00.
A batch never delivered has an undefined median, never 0, and a
header-only CSV carrying the column. A version with no files is
a real 0 inside the median (counts 0/2/9, median 2.00), and
files with no version number stay out. Median definition:
NIST/SEMATECH e-Handbook 1.3.5.1.
"""

import csv
import io
import unittest
from decimal import Decimal

from labelward import exporters
from labelward.import_csv import parse_csv
from labelward.pages.delivery_history_print import median_files_per_version
from tests.http_helper import HttpDay
from tests.test_final_correction import ann, build_main

LABELS = ["positive", "negative", "neutral"]


class DeliveryMedianFilesTest(unittest.TestCase):
    def test_helper_counts(self) -> None:
        self.assertEqual(
            median_files_per_version([1, 2, 3], [2, 2] + [3] * 9 + [None]),
            Decimal(2),
        )
        self.assertIsNone(median_files_per_version([], [None]))

    def test_median_files_per_version_screen_print_csv(self) -> None:
        day = HttpDay()
        try:
            _main, companion, _by_id, _v1 = build_main(day.store)
            items = {
                item["external_id"]: item for item in day.store.list_items(companion)
            }
            exporters.correct_final(
                day.store,
                items["1"]["id"],
                ann("negative"),
                "Client confirmed the refund landed.",
                "First final read the promise, not the landed refund.",
                "Lead4895",
            )
            exporters.make_delivery(
                day.store, companion, "label_studio", created_by="Lead4895"
            )
            counts: dict[int, int] = {}
            for delivery in day.store.list_deliveries(companion):
                counts[delivery["version_no"]] = (
                    counts.get(delivery["version_no"], 0) + 1
                )
            self.assertEqual(counts, {1: 3, 2: 4})
            status, page = day.get(f"/batch/{companion}/deliver")
            self.assertEqual(status, 200)
            self.assertIn("Median files per delivery version: 3.50", page)
            status, sheet = day.get(f"/batch/{companion}/deliveries/print")
            self.assertEqual(status, 200)
            self.assertIn("Median files per delivery version 3.50", sheet)
            status, raw = day.get(f"/batch/{companion}/deliveries.csv")
            self.assertEqual(status, 200)
            rows = list(csv.DictReader(io.StringIO(raw)))
            self.assertEqual(len(rows), 7)
            self.assertEqual(
                {row["median_files_per_version"] for row in rows}, {"3.50"}
            )
            exporters.correct_final(
                day.store,
                items["2"]["id"],
                ann("positive"),
                "Client confirmed the second refund landed.",
                "Second final read the promise, not the landed refund.",
                "Lead4895",
            )
            status, page = day.get(f"/batch/{companion}/deliver")
            self.assertEqual(status, 200)
            self.assertIn("Median files per delivery version: 4.00", page)
            status, raw = day.get(f"/batch/{companion}/deliveries.csv")
            self.assertEqual(status, 200)
            rows = list(csv.DictReader(io.StringIO(raw)))
            self.assertEqual(len(rows), 11)
            self.assertEqual(
                {row["median_files_per_version"] for row in rows}, {"4.00"}
            )
        finally:
            day.close()

    def test_never_delivered_is_undefined(self) -> None:
        day = HttpDay()
        try:
            result = parse_csv("id,text\ne-1,one\n", LABELS)
            self.assertFalse(result["errors"])
            empty_id, _ = day.store.create_batch_from_import(
                "Never delivered 4895", "classification", LABELS, "csv", result
            )
            assert isinstance(empty_id, int)
            status, page = day.get(f"/batch/{empty_id}/deliver")
            self.assertEqual(status, 200)
            self.assertIn("Median files per delivery version: undefined", page)
            status, sheet = day.get(f"/batch/{empty_id}/deliveries/print")
            self.assertEqual(status, 200)
            self.assertIn("Median files per delivery version undefined", sheet)
            status, raw = day.get(f"/batch/{empty_id}/deliveries.csv")
            self.assertEqual(status, 200)
            reader = csv.DictReader(io.StringIO(raw))
            self.assertIn("median_files_per_version", reader.fieldnames or [])
            self.assertEqual(list(reader), [])
        finally:
            day.close()
