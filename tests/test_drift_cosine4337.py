"""Cosine similarity beside TVD/JSD/Hellinger on label drift.

Hand-calculated first (sheet 4337, sheet2941 fixture): A shares
positive .5, negative .3, neutral .2, spam 0; B .2/.5/.2/.1.
Dot product = .10 + .15 + .04 + 0 = 0.29; sum of squares A =
.25+.09+.04 = 0.38 and B = .04+.25+.04+.01 = 0.34, so cosine
similarity = 0.29 / sqrt(0.38 * 0.34) = 0.8068. Second hand
example: A cat .75/dog .25 against B cat .25/dog .75 gives dot
0.375 and sum of squares 0.625 on each side, cosine 0.6000.
Identical direction gives 1.0000, disjoint labels a real 0.0000,
and a batch with no finals leaves it undefined, never 0. No
threshold and no verdict are computed.
"""

import csv
import io
import unittest

from labelward.drift import drift_csv, drift_report
from tests.http_helper import HttpDay
from tests.test_drift2941 import LABELS_A, LABELS_B, batch_file, distribution


class DriftCosineReportTest(unittest.TestCase):
    def test_cosine_hand_values(self) -> None:
        report = drift_report(
            "a",
            distribution("final labels", {"positive": 5, "negative": 3, "neutral": 2}),
            "b",
            distribution(
                "final labels",
                {"positive": 2, "negative": 5, "neutral": 2, "spam": 1},
            ),
        )
        self.assertIsNotNone(report["cosine_similarity"])
        self.assertAlmostEqual(report["cosine_similarity"] or -1, 0.8068, places=4)
        rows = list(csv.DictReader(io.StringIO(drift_csv(report))))
        for row in rows:
            self.assertEqual(row["cosine_similarity"], "0.8068")

        swapped = drift_report(
            "a",
            distribution("final labels", {"cat": 3, "dog": 1}),
            "b",
            distribution("final labels", {"cat": 1, "dog": 3}),
        )
        self.assertAlmostEqual(swapped["cosine_similarity"] or -1, 0.6000, places=4)

    def test_cosine_identical_disjoint_and_empty(self) -> None:
        same = drift_report(
            "a",
            distribution("final labels", {"cat": 3, "dog": 1}),
            "b",
            distribution("final labels", {"cat": 6, "dog": 2}),
        )
        self.assertIsNotNone(same["cosine_similarity"])
        self.assertAlmostEqual(same["cosine_similarity"] or 0.0, 1.0, places=9)
        disjoint = drift_report(
            "a",
            distribution("final labels", {"cat": 2}),
            "b",
            distribution("final labels", {"dog": 2}),
        )
        self.assertIsNotNone(disjoint["cosine_similarity"])
        self.assertEqual(disjoint["cosine_similarity"], 0.0)
        empty = drift_report(
            "a",
            distribution("final labels", {}),
            "b",
            distribution("final labels", {"cat": 2}),
        )
        self.assertIsNone(empty["cosine_similarity"])
        rows = list(csv.DictReader(io.StringIO(drift_csv(empty))))
        self.assertEqual(rows[0]["cosine_similarity"], "")


class DriftCosineScreenTest(unittest.TestCase):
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

    def test_cosine_on_screen_print_and_csv(self) -> None:
        status, page = self.day.get(f"/batch/{self.batch_a}/drift?other={self.batch_b}")
        self.assertEqual(status, 200)
        self.assertIn("Cosine similarity: 0.8068", page)
        self.assertIn("Salton", page)

        status, page = self.day.get(
            f"/batch/{self.batch_a}/drift/print?other={self.batch_b}"
        )
        self.assertEqual(status, 200)
        self.assertIn("Cosine similarity: 0.8068", page)

        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_a}/drift.csv?other={self.batch_b}"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertTrue(rows)
        for row in rows:
            self.assertEqual(row["cosine_similarity"], "0.8068")
            self.assertEqual(row["hellinger_distance"], "0.3106")


if __name__ == "__main__":
    unittest.main()
