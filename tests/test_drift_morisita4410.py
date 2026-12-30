"""Morisita-Horn similarity beside cosine/KL on label drift.

Worked example first (sheet2941 fixture): A shares positive .5,
negative .3, neutral .2, spam 0; B .2/.5/.2/.1. The dot product
sum(p_i * q_i) is .10 + .15 + .04 + 0 = .29, sum p_i^2 is
.25 + .09 + .04 = .38, and sum q_i^2 is .04 + .25 + .04 + .01
= .34, so the Morisita-Horn similarity
2 * sum(p_i * q_i) / (sum p_i^2 + sum q_i^2) is .58 / .72
= 0.8056. Second example: A cat .75/dog .25 against B cat
.25/dog .75 gives dot .375 and squared sums .625 each, so
.75 / 1.25 = 0.6000. Identical distributions give a real
1.0000, disjoint labels a real 0.0000, and a batch with no
finals leaves it undefined, never 0. No threshold and no
verdict are computed.
"""

import csv
import io
import unittest

from labelward.drift import drift_csv, drift_report
from tests.http_helper import HttpDay
from tests.test_drift2941 import LABELS_A, LABELS_B, batch_file, distribution


class DriftMorisitaReportTest(unittest.TestCase):
    def test_morisita_worked_values(self) -> None:
        report = drift_report(
            "a",
            distribution("final labels", {"positive": 5, "negative": 3, "neutral": 2}),
            "b",
            distribution(
                "final labels",
                {"positive": 2, "negative": 5, "neutral": 2, "spam": 1},
            ),
        )
        self.assertIsNotNone(report["morisita_horn_similarity"])
        self.assertAlmostEqual(
            report["morisita_horn_similarity"] or -1, 0.8056, places=4
        )
        rows = list(csv.DictReader(io.StringIO(drift_csv(report))))
        for row in rows:
            self.assertEqual(row["morisita_horn_similarity"], "0.8056")

        reversed_pair = drift_report(
            "a",
            distribution("final labels", {"cat": 3, "dog": 1}),
            "b",
            distribution("final labels", {"cat": 1, "dog": 3}),
        )
        self.assertAlmostEqual(
            reversed_pair["morisita_horn_similarity"] or -1, 0.6000, places=4
        )

    def test_morisita_identical_disjoint_and_empty(self) -> None:
        same = drift_report(
            "a",
            distribution("final labels", {"cat": 3, "dog": 1}),
            "b",
            distribution("final labels", {"cat": 6, "dog": 2}),
        )
        self.assertEqual(same["morisita_horn_similarity"], 1.0)
        disjoint = drift_report(
            "a",
            distribution("final labels", {"cat": 2}),
            "b",
            distribution("final labels", {"dog": 3}),
        )
        self.assertEqual(disjoint["morisita_horn_similarity"], 0.0)
        empty = drift_report(
            "a",
            distribution("final labels", {}),
            "b",
            distribution("final labels", {"cat": 2}),
        )
        self.assertIsNone(empty["morisita_horn_similarity"])
        rows = list(csv.DictReader(io.StringIO(drift_csv(empty))))
        self.assertEqual(rows[0]["morisita_horn_similarity"], "")


class DriftMorisitaScreenTest(unittest.TestCase):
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

    def test_morisita_on_screen_print_and_csv(self) -> None:
        status, page = self.day.get(f"/batch/{self.batch_a}/drift?other={self.batch_b}")
        self.assertEqual(status, 200)
        self.assertIn("Morisita-Horn similarity", page)
        self.assertIn("0.8056", page)
        self.assertIn("Morisita", page)

        status, page = self.day.get(
            f"/batch/{self.batch_a}/drift/print?other={self.batch_b}"
        )
        self.assertEqual(status, 200)
        self.assertIn("Morisita-Horn similarity", page)
        self.assertIn("0.8056", page)

        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_a}/drift.csv?other={self.batch_b}"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertTrue(rows)
        for row in rows:
            self.assertEqual(row["morisita_horn_similarity"], "0.8056")
            self.assertEqual(row["kullback_leibler_divergence_bits"], "0.4399")


if __name__ == "__main__":
    unittest.main()
