"""Kullback-Leibler divergence beside JSD/Hellinger on drift.

Worked example first (sheet2941 fixture): A shares positive .5,
negative .3, neutral .2, spam 0; B .2/.5/.2/.1. The directed
divergence D(A||B) in bits is sum p_i log2(p_i/q_i) over labels
with p_i > 0: .5*log2(2.5) + .3*log2(0.6) + .2*log2(1)
= 0.660964 - 0.221090 + 0 = 0.4399 bits. Second example:
A cat .75/dog .25 against B cat .25/dog .75 gives
.75*log2(3) + .25*log2(1/3) = 0.7925 bits. Direction matters:
swapping the batches changes the value, and when a label present
in A is absent from B the divergence is undefined (never an
invented infinity or a smoothed value). Identical distributions
give a real 0.0000, and a batch with no finals leaves it
undefined, never 0. No threshold and no verdict are computed.
"""

import csv
import io
import unittest

from labelward.drift import drift_csv, drift_report
from tests.http_helper import HttpDay
from tests.test_drift2941 import LABELS_A, LABELS_B, batch_file, distribution


class DriftKlReportTest(unittest.TestCase):
    def test_kl_worked_values(self) -> None:
        report = drift_report(
            "a",
            distribution("final labels", {"positive": 5, "negative": 3, "neutral": 2}),
            "b",
            distribution(
                "final labels",
                {"positive": 2, "negative": 5, "neutral": 2, "spam": 1},
            ),
        )
        self.assertIsNotNone(report["kullback_leibler_divergence_bits"])
        self.assertAlmostEqual(
            report["kullback_leibler_divergence_bits"] or -1, 0.4399, places=4
        )
        rows = list(csv.DictReader(io.StringIO(drift_csv(report))))
        for row in rows:
            self.assertEqual(row["kullback_leibler_divergence_bits"], "0.4399")

        swapped = drift_report(
            "a",
            distribution("final labels", {"cat": 3, "dog": 1}),
            "b",
            distribution("final labels", {"cat": 1, "dog": 3}),
        )
        self.assertAlmostEqual(
            swapped["kullback_leibler_divergence_bits"] or -1, 0.7925, places=4
        )

    def test_kl_identical_absent_and_empty(self) -> None:
        same = drift_report(
            "a",
            distribution("final labels", {"cat": 3, "dog": 1}),
            "b",
            distribution("final labels", {"cat": 6, "dog": 2}),
        )
        self.assertEqual(same["kullback_leibler_divergence_bits"], 0.0)
        absent = drift_report(
            "a",
            distribution("final labels", {"cat": 2, "dog": 1}),
            "b",
            distribution("final labels", {"cat": 2}),
        )
        self.assertIsNone(absent["kullback_leibler_divergence_bits"])
        rows = list(csv.DictReader(io.StringIO(drift_csv(absent))))
        self.assertEqual(rows[0]["kullback_leibler_divergence_bits"], "")
        empty = drift_report(
            "a",
            distribution("final labels", {}),
            "b",
            distribution("final labels", {"cat": 2}),
        )
        self.assertIsNone(empty["kullback_leibler_divergence_bits"])


class DriftKlScreenTest(unittest.TestCase):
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

    def test_kl_on_screen_print_and_csv(self) -> None:
        status, page = self.day.get(f"/batch/{self.batch_a}/drift?other={self.batch_b}")
        self.assertEqual(status, 200)
        self.assertIn("Kullback-Leibler divergence", page)
        self.assertIn("0.4399 bits", page)
        self.assertIn("Kullback", page)

        status, page = self.day.get(
            f"/batch/{self.batch_a}/drift/print?other={self.batch_b}"
        )
        self.assertEqual(status, 200)
        self.assertIn("0.4399 bits", page)

        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_a}/drift.csv?other={self.batch_b}"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertTrue(rows)
        for row in rows:
            self.assertEqual(row["kullback_leibler_divergence_bits"], "0.4399")
            self.assertEqual(row["cosine_similarity"], "0.8068")


if __name__ == "__main__":
    unittest.main()
