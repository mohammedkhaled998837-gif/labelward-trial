"""Ruzicka similarity beside chi-square distance on label drift.

Worked example first (sheet2941 fixture): A shares positive .5,
negative .3, neutral .2, spam 0; B .2/.5/.2/.1. The Ruzicka
similarity over the shares is sum min(p_i, q_i) / sum max(p_i, q_i):
min sum .2 + .3 + .2 + 0 = 0.7, max sum .5 + .5 + .2 + .1 = 1.3,
so 7/13 = 0.5385. Second example: A cat .75/dog .25 against B cat
.25/dog .75 gives min sum .5 over max sum 1.5 = 1/3 = 0.3333.
Identical shares give a real 1.0000 even at different totals,
disjoint labels give a real 0.0000, and a batch with no finals
leaves it undefined, never 0. No threshold and no verdict are
computed.
"""

import csv
import io
import unittest

from labelward.drift import drift_csv, drift_report
from tests.http_helper import HttpDay
from tests.test_drift2941 import LABELS_A, LABELS_B, batch_file, distribution


class DriftRuzickaReportTest(unittest.TestCase):
    def test_ruzicka_worked_values(self) -> None:
        report = drift_report(
            "a",
            distribution("final labels", {"positive": 5, "negative": 3, "neutral": 2}),
            "b",
            distribution(
                "final labels",
                {"positive": 2, "negative": 5, "neutral": 2, "spam": 1},
            ),
        )
        self.assertIsNotNone(report["ruzicka_similarity"])
        self.assertAlmostEqual(report["ruzicka_similarity"] or -1, 7 / 13, places=10)
        rows = list(csv.DictReader(io.StringIO(drift_csv(report))))
        for row in rows:
            self.assertEqual(row["ruzicka_similarity"], "0.5385")

        swapped = drift_report(
            "a",
            distribution("final labels", {"cat": 3, "dog": 1}),
            "b",
            distribution("final labels", {"cat": 1, "dog": 3}),
        )
        self.assertAlmostEqual(swapped["ruzicka_similarity"] or -1, 1 / 3, places=10)

    def test_ruzicka_identical_disjoint_and_empty(self) -> None:
        same = drift_report(
            "a",
            distribution("final labels", {"cat": 3, "dog": 1}),
            "b",
            distribution("final labels", {"cat": 6, "dog": 2}),
        )
        self.assertEqual(same["ruzicka_similarity"], 1.0)
        disjoint = drift_report(
            "a",
            distribution("final labels", {"cat": 2}),
            "b",
            distribution("final labels", {"dog": 2}),
        )
        self.assertEqual(disjoint["ruzicka_similarity"], 0.0)
        empty = drift_report(
            "a",
            distribution("final labels", {}),
            "b",
            distribution("final labels", {"cat": 2}),
        )
        self.assertIsNone(empty["ruzicka_similarity"])
        rows = list(csv.DictReader(io.StringIO(drift_csv(empty))))
        self.assertEqual(rows[0]["ruzicka_similarity"], "")


class DriftRuzickaScreenTest(unittest.TestCase):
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

    def test_ruzicka_on_screen_print_and_csv(self) -> None:
        status, page = self.day.get(f"/batch/{self.batch_a}/drift?other={self.batch_b}")
        self.assertEqual(status, 200)
        self.assertIn("Ruzicka similarity", page)
        self.assertIn("0.5385", page)
        self.assertIn("Ruzicka 1958", page)

        status, page = self.day.get(
            f"/batch/{self.batch_a}/drift/print?other={self.batch_b}"
        )
        self.assertEqual(status, 200)
        self.assertIn("Ruzicka similarity", page)
        self.assertIn("0.5385", page)

        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_a}/drift.csv?other={self.batch_b}"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertTrue(rows)
        for row in rows:
            self.assertEqual(row["ruzicka_similarity"], "0.5385")


if __name__ == "__main__":
    unittest.main()
