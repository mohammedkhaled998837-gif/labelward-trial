"""Bray-Curtis dissimilarity beside Canberra on label drift.

Worked example first (sheet2941 fixture): A counts positive 5,
negative 3, neutral 2, spam 0; B 2/5/2/1. The Bray-Curtis
dissimilarity over the counts is sum |a_i - b_i| / (total A +
total B): (3 + 2 + 0 + 1) / (10 + 10) = 6/20 = 0.3000. Second
example: A cat 3/dog 1 against B cat 1/dog 3 gives
(2 + 2) / (4 + 4) = 0.5000. Because it reads counts, not
shares, identical shares at different totals are not zero:
cat 3/dog 1 against cat 6/dog 2 gives (3 + 1) / (4 + 8)
= 0.3333, and the screen says counts so the size difference
is named, not hidden. Identical counts give a real 0.0000,
disjoint labels give 1.0000, and a batch with no finals
leaves it undefined, never 0. No threshold and no verdict
are computed.
"""

import csv
import io
import unittest

from labelward.drift import drift_csv, drift_report
from tests.http_helper import HttpDay
from tests.test_drift2941 import LABELS_A, LABELS_B, batch_file, distribution


class DriftBrayCurtisReportTest(unittest.TestCase):
    def test_bray_curtis_worked_values(self) -> None:
        report = drift_report(
            "a",
            distribution("final labels", {"positive": 5, "negative": 3, "neutral": 2}),
            "b",
            distribution(
                "final labels",
                {"positive": 2, "negative": 5, "neutral": 2, "spam": 1},
            ),
        )
        self.assertIsNotNone(report["bray_curtis_dissimilarity"])
        self.assertAlmostEqual(
            report["bray_curtis_dissimilarity"] or -1, 0.3000, places=4
        )
        rows = list(csv.DictReader(io.StringIO(drift_csv(report))))
        for row in rows:
            self.assertEqual(row["bray_curtis_dissimilarity"], "0.3000")

        swapped = drift_report(
            "a",
            distribution("final labels", {"cat": 3, "dog": 1}),
            "b",
            distribution("final labels", {"cat": 1, "dog": 3}),
        )
        self.assertAlmostEqual(
            swapped["bray_curtis_dissimilarity"] or -1, 0.5000, places=4
        )

    def test_bray_curtis_counts_not_shares_and_edges(self) -> None:
        same_shares = drift_report(
            "a",
            distribution("final labels", {"cat": 3, "dog": 1}),
            "b",
            distribution("final labels", {"cat": 6, "dog": 2}),
        )
        self.assertAlmostEqual(
            same_shares["bray_curtis_dissimilarity"] or -1, 1 / 3, places=4
        )
        same_counts = drift_report(
            "a",
            distribution("final labels", {"cat": 3, "dog": 1}),
            "b",
            distribution("final labels", {"cat": 3, "dog": 1}),
        )
        self.assertEqual(same_counts["bray_curtis_dissimilarity"], 0.0)
        disjoint = drift_report(
            "a",
            distribution("final labels", {"cat": 2}),
            "b",
            distribution("final labels", {"dog": 2}),
        )
        self.assertEqual(disjoint["bray_curtis_dissimilarity"], 1.0)
        empty = drift_report(
            "a",
            distribution("final labels", {}),
            "b",
            distribution("final labels", {"cat": 2}),
        )
        self.assertIsNone(empty["bray_curtis_dissimilarity"])
        rows = list(csv.DictReader(io.StringIO(drift_csv(empty))))
        self.assertEqual(rows[0]["bray_curtis_dissimilarity"], "")


class DriftBrayCurtisScreenTest(unittest.TestCase):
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

    def test_bray_curtis_on_screen_print_and_csv(self) -> None:
        status, page = self.day.get(f"/batch/{self.batch_a}/drift?other={self.batch_b}")
        self.assertEqual(status, 200)
        self.assertIn("Bray-Curtis dissimilarity", page)
        self.assertIn("0.3000", page)
        self.assertIn("Bray", page)

        status, page = self.day.get(
            f"/batch/{self.batch_a}/drift/print?other={self.batch_b}"
        )
        self.assertEqual(status, 200)
        self.assertIn("Bray-Curtis dissimilarity", page)
        self.assertIn("0.3000", page)

        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_a}/drift.csv?other={self.batch_b}"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertTrue(rows)
        for row in rows:
            self.assertEqual(row["bray_curtis_dissimilarity"], "0.3000")


if __name__ == "__main__":
    unittest.main()
