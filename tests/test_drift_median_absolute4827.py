"""Median absolute share change beside total variation on drift.

Worked example first (sheet2941 fixture): A shares positive 50,
negative 30, neutral 20, spam 0; B 20/50/20/10. Absolute share
changes are 30, 20, 0 and 10 percentage points; sorted 0/10/20/30,
so the median (mean of the two middle values) is 15.0000
percentage points beside a total variation distance of 30.0000.
Second example: cat 75/dog 25 against cat 25/dog 75 gives absolute
changes 50 and 50, median 50.0000. Identical shares give a real
0.0000, and a batch with no finals leaves it undefined, never 0.
No drift threshold and no verdict are computed.
"""

import csv
import io
import unittest
from decimal import Decimal

from labelward.drift import drift_csv, drift_report
from tests.http_helper import HttpDay
from tests.test_drift2941 import LABELS_A, LABELS_B, batch_file, distribution


class DriftMedianAbsoluteReportTest(unittest.TestCase):
    def test_median_absolute_worked_values(self) -> None:
        report = drift_report(
            "a",
            distribution("final labels", {"positive": 5, "negative": 3, "neutral": 2}),
            "b",
            distribution(
                "final labels",
                {"positive": 2, "negative": 5, "neutral": 2, "spam": 1},
            ),
        )
        self.assertEqual(report["median_absolute_change_percent_points"], Decimal("15"))
        self.assertEqual(
            report["total_variation_distance_percent_points"], Decimal("30")
        )
        rows = list(csv.DictReader(io.StringIO(drift_csv(report))))
        for row in rows:
            self.assertEqual(row["median_absolute_change_percent_points"], "15.0000")

        swapped = drift_report(
            "a",
            distribution("final labels", {"cat": 3, "dog": 1}),
            "b",
            distribution("final labels", {"cat": 1, "dog": 3}),
        )
        self.assertEqual(
            swapped["median_absolute_change_percent_points"], Decimal("50")
        )

    def test_median_absolute_identical_and_empty(self) -> None:
        same = drift_report(
            "a",
            distribution("final labels", {"cat": 3, "dog": 1}),
            "b",
            distribution("final labels", {"cat": 6, "dog": 2}),
        )
        self.assertEqual(same["median_absolute_change_percent_points"], Decimal(0))
        empty = drift_report(
            "a",
            distribution("final labels", {}),
            "b",
            distribution("final labels", {"cat": 2}),
        )
        self.assertIsNone(empty["median_absolute_change_percent_points"])
        rows = list(csv.DictReader(io.StringIO(drift_csv(empty))))
        self.assertEqual(rows[0]["median_absolute_change_percent_points"], "")


class DriftMedianAbsoluteScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.batch_a = self._import("drift-a", LABELS_A, "A")
        self.batch_b = self._import("drift-b", LABELS_B, "B")

    def tearDown(self) -> None:
        self.day.close()

    def _import(self, name: str, labels: list[str], prefix: str) -> int:
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": name,
                "format": "label_studio",
                "task_type": "classification",
                "label_set": "positive\nnegative\nneutral\nspam",
                "encoding": "utf-8",
                "text_field": "text",
                "image_field": "image",
                "label_from_name": "sentiment",
                "date_field": "",
                "annotator_map": "11=Lina\n12=Yara",
                "date_order": "unambiguous",
            },
            "batch_file",
            f"{name}.json",
            batch_file(labels, prefix),
        )
        self.assertEqual(status, 303, location)
        self.assertNotIn("err=", location or "")
        return int(max(batch["id"] for batch in self.store.list_batches()))

    def test_median_absolute_on_screen_print_and_csv(self) -> None:
        status, page = self.day.get(f"/batch/{self.batch_a}/drift?other={self.batch_b}")
        self.assertEqual(status, 200)
        self.assertIn("Median absolute share change", page)
        self.assertIn("15.0000 percentage points", page)

        status, page = self.day.get(
            f"/batch/{self.batch_a}/drift/print?other={self.batch_b}"
        )
        self.assertEqual(status, 200)
        self.assertIn("Median absolute share change", page)
        self.assertIn("15.0000 percentage points", page)

        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_a}/drift.csv?other={self.batch_b}"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertTrue(rows)
        for row in rows:
            self.assertEqual(row["median_absolute_change_percent_points"], "15.0000")


if __name__ == "__main__":
    unittest.main()
