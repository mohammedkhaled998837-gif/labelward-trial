"""Jensen-Shannon divergence beside total variation on label drift.

Hand-calculated first (sheet 4128, sheet2941 fixture): A shares
positive .5, negative .3, neutral .2, spam 0; B .2/.5/.2/.1;
M=(A+B)/2 = .35/.4/.2/.05. KL(A||M)=0.1328, KL(B||M)=0.0995,
JSD=(0.1328+0.0995)/2=0.1161 bits (log base 2). Identical
distributions give 0.0000, disjoint labels 1.0000, and a batch
with no finals leaves JSD undefined, never 0. No threshold and
no verdict are computed.
"""

import csv
import io
import unittest

from labelward.drift import drift_csv, drift_report
from tests.http_helper import HttpDay
from tests.test_drift2941 import LABELS_A, LABELS_B, batch_file, distribution


class DriftJsdReportTest(unittest.TestCase):
    def test_jsd_hand_values(self) -> None:
        report = drift_report(
            "a",
            distribution("final labels", {"positive": 5, "negative": 3, "neutral": 2}),
            "b",
            distribution(
                "final labels",
                {"positive": 2, "negative": 5, "neutral": 2, "spam": 1},
            ),
        )
        self.assertIsNotNone(report["jensen_shannon_divergence_bits"])
        self.assertAlmostEqual(
            report["jensen_shannon_divergence_bits"] or -1, 0.1161, places=4
        )
        rows = list(csv.DictReader(io.StringIO(drift_csv(report))))
        for row in rows:
            self.assertEqual(row["jensen_shannon_divergence_bits"], "0.1161")

    def test_jsd_identical_disjoint_and_empty(self) -> None:
        same = drift_report(
            "a",
            distribution("final labels", {"cat": 3, "dog": 1}),
            "b",
            distribution("final labels", {"cat": 6, "dog": 2}),
        )
        self.assertEqual(same["jensen_shannon_divergence_bits"], 0.0)
        disjoint = drift_report(
            "a",
            distribution("final labels", {"cat": 2}),
            "b",
            distribution("final labels", {"dog": 2}),
        )
        self.assertAlmostEqual(
            disjoint["jensen_shannon_divergence_bits"] or -1, 1.0, places=9
        )
        empty = drift_report(
            "a",
            distribution("final labels", {}),
            "b",
            distribution("final labels", {"cat": 2}),
        )
        self.assertIsNone(empty["jensen_shannon_divergence_bits"])
        rows = list(csv.DictReader(io.StringIO(drift_csv(empty))))
        self.assertEqual(rows[0]["jensen_shannon_divergence_bits"], "")


class DriftJsdScreenTest(unittest.TestCase):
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

    def test_jsd_on_screen_print_and_csv(self) -> None:
        status, page = self.day.get(f"/batch/{self.batch_a}/drift?other={self.batch_b}")
        self.assertEqual(status, 200)
        self.assertIn("Jensen-Shannon divergence: 0.1161 bits", page)
        self.assertIn("10.1109/18.61115", page)

        status, page = self.day.get(
            f"/batch/{self.batch_a}/drift/print?other={self.batch_b}"
        )
        self.assertEqual(status, 200)
        self.assertIn("Jensen-Shannon divergence: 0.1161 bits", page)

        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_a}/drift.csv?other={self.batch_b}"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertTrue(rows)
        for row in rows:
            self.assertEqual(row["jensen_shannon_divergence_bits"], "0.1161")
            self.assertEqual(row["total_variation_distance_percent_points"], "30.0000")


if __name__ == "__main__":
    unittest.main()
