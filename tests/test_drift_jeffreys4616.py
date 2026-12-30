"""Jeffreys divergence beside directed KL on label drift.

Hand example first: this batch positive 3, negative 1 (shares
.75/.25); other positive 2, negative 2 (shares .50/.50). The
symmetric Jeffreys divergence in bits is
sum (p_i - q_i) * log2(p_i / q_i)
= .25*log2(1.5) + .25 = 0.3962 bits. Cat/dog .75/.25 against
.25/.75 gives log2(3) = 1.5850 bits in either direction.
Identical distributions give a real 0.0000 even at different
totals. A label present in either batch and absent from the
other, or a batch with no finals, leaves it undefined, never an
invented infinity, a smoothed value, or 0. No threshold and no
verdict are computed.
"""

import csv
import io
import unittest

from labelward.drift import drift_csv, drift_report
from tests.http_helper import HttpDay
from tests.test_drift2941 import batch_file, distribution


class DriftJeffreysReportTest(unittest.TestCase):
    def test_jeffreys_worked_values_and_symmetry(self) -> None:
        report = drift_report(
            "a",
            distribution("final labels", {"positive": 3, "negative": 1}),
            "b",
            distribution("final labels", {"positive": 2, "negative": 2}),
        )
        self.assertIsNotNone(report["jeffreys_divergence_bits"])
        self.assertAlmostEqual(
            report["jeffreys_divergence_bits"] or -1, 0.3962, places=4
        )
        rows = list(csv.DictReader(io.StringIO(drift_csv(report))))
        for row in rows:
            self.assertEqual(row["jeffreys_divergence_bits"], "0.3962")

        forward = drift_report(
            "a",
            distribution("final labels", {"cat": 3, "dog": 1}),
            "b",
            distribution("final labels", {"cat": 1, "dog": 3}),
        )
        backward = drift_report(
            "b",
            distribution("final labels", {"cat": 1, "dog": 3}),
            "a",
            distribution("final labels", {"cat": 3, "dog": 1}),
        )
        self.assertAlmostEqual(
            forward["jeffreys_divergence_bits"] or -1, 1.5850, places=4
        )
        self.assertAlmostEqual(
            forward["jeffreys_divergence_bits"] or -1,
            backward["jeffreys_divergence_bits"] or -2,
            places=12,
        )

    def test_jeffreys_identical_absent_and_empty(self) -> None:
        same = drift_report(
            "a",
            distribution("final labels", {"cat": 3, "dog": 1}),
            "b",
            distribution("final labels", {"cat": 6, "dog": 2}),
        )
        self.assertEqual(same["jeffreys_divergence_bits"], 0.0)
        absent = drift_report(
            "a",
            distribution("final labels", {"cat": 2, "dog": 1}),
            "b",
            distribution("final labels", {"cat": 2}),
        )
        self.assertIsNone(absent["jeffreys_divergence_bits"])
        rows = list(csv.DictReader(io.StringIO(drift_csv(absent))))
        self.assertEqual(rows[0]["jeffreys_divergence_bits"], "")
        empty = drift_report(
            "a",
            distribution("final labels", {}),
            "b",
            distribution("final labels", {"cat": 2}),
        )
        self.assertIsNone(empty["jeffreys_divergence_bits"])


class DriftJeffreysScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.batch_a = self._import("drift-a", ["positive"] * 3 + ["negative"], "A")
        self.batch_b = self._import("drift-b", ["positive"] * 2 + ["negative"] * 2, "B")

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

    def test_jeffreys_on_screen_print_and_csv(self) -> None:
        status, page = self.day.get(f"/batch/{self.batch_a}/drift?other={self.batch_b}")
        self.assertEqual(status, 200)
        self.assertIn("Jeffreys divergence", page)
        self.assertIn("0.3962 bits", page)
        self.assertIn("Jeffreys 1946", page)

        status, page = self.day.get(
            f"/batch/{self.batch_a}/drift/print?other={self.batch_b}"
        )
        self.assertEqual(status, 200)
        self.assertIn("Jeffreys divergence", page)
        self.assertIn("0.3962 bits", page)

        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_a}/drift.csv?other={self.batch_b}"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertTrue(rows)
        for row in rows:
            self.assertEqual(row["jeffreys_divergence_bits"], "0.3962")


if __name__ == "__main__":
    unittest.main()
