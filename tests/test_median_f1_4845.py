"""Median per-label F1 beside macro and weighted F1.

Calculated by hand first. Sara against finals, labels
alpha/beta/gamma/delta:
alpha finals 4, predicted alpha 3 and beta 1, with one beta
final predicted alpha: TP=3, FP=1, FN=1, F1=6/8=0.7500.
Beta finals 4, predicted alpha 1, beta 2, gamma 1, with alpha
and gamma finals predicted beta: TP=2, FP=2, FN=2,
F1=4/8=0.5000. Gamma finals 2, predicted beta 1 and gamma 1,
with one beta final predicted gamma: TP=1, FP=1, FN=1,
F1=2/4=0.5000. Delta is neither final nor predicted, so its
F1 is undefined and excluded. Sorted defined F1 values are
0.5000, 0.5000, 0.7500; median F1 is 0.5000 over 3 labels,
beside macro F1 0.5833 and weighted F1 0.6000.

Even count: F1 values 8/9 and 2/3 have median
(8/9 + 6/9) / 2 = 7/9 = 0.7778. No defined F1 is undefined,
never 0, and no pass/fail band is applied.
"""

import csv
import io
import unittest

from labelward.confusion import confusion_csv, confusion_report
from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["alpha", "beta", "gamma", "delta"]
FINALS = ["alpha"] * 4 + ["beta"] * 4 + ["gamma"] * 2
SARA = [
    "alpha",
    "alpha",
    "alpha",
    "beta",
    "alpha",
    "beta",
    "beta",
    "gamma",
    "beta",
    "gamma",
]


class MedianF1Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        sara, _ = self.store.add_labeler("Sara")
        omar, _ = self.store.add_labeler("Omar")
        lines = ["id,text"] + [f"T{i},message {i}" for i in range(1, 11)]
        result = parse_csv("\n".join(lines) + "\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "median-f1-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        self.store.assign_batch(batch_id, [sara["id"], omar["id"]], 10)
        by_key = {}
        for labeler in (sara, omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                by_key[(assignment["external_id"], labeler["name"])] = assignment
        for index, final in enumerate(FINALS):
            external_id = f"T{index + 1}"
            self.store.submit(
                by_key[(external_id, "Sara")]["id"],
                [{"label": SARA[index], "bbox": None, "coord": None}],
            )
            self.store.submit(
                by_key[(external_id, "Omar")]["id"],
                [{"label": final, "bbox": None, "coord": None}],
            )
        items = {item["external_id"]: item for item in self.store.list_items(batch_id)}
        for index, final in enumerate(FINALS):
            if SARA[index] != final:
                self.store.adjudicate(
                    items[f"T{index + 1}"]["id"],
                    [{"label": final, "bbox": None, "coord": None}],
                    "Lead decision.",
                    "QA lead",
                )

    def tearDown(self) -> None:
        self.day.close()

    def test_median_on_screen_print_and_csv(self) -> None:
        report = self.store.confusion_matrices(self.batch_id)
        sara = next(row for row in report["labelers"] if row["labeler_name"] == "Sara")
        self.assertAlmostEqual(sara["median_f1"], 0.5, places=10)
        self.assertEqual(sara["median_f1_labels"], 3)
        self.assertAlmostEqual(sara["macro_f1"], 7 / 12, places=10)
        self.assertAlmostEqual(sara["weighted_f1"], 0.6, places=10)

        status, page = self.day.get(f"/batch/{self.batch_id}/confusion")
        self.assertEqual(status, 200)
        self.assertIn("median F1 0.5000 over 3 label(s)", page)

        status, page = self.day.get(f"/batch/{self.batch_id}/confusion/print")
        self.assertEqual(status, 200)
        self.assertIn("median F1 0.5000 over 3 label(s)", page)

        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_id}/confusion.csv"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        sara_rows = [row for row in rows if row["labeler"] == "Sara"]
        self.assertEqual(len(sara_rows), 4)
        self.assertEqual({row["median_f1"] for row in sara_rows}, {"0.5000"})
        self.assertEqual({row["median_f1_labels"] for row in sara_rows}, {"3"})

    def test_even_count_and_undefined(self) -> None:
        pairs = (
            [("pos", "pos")] * 8
            + [("neg", "pos")]
            + [("pos", "neg")]
            + [("neg", "neg")] * 2
        )
        answers = [(1, "Sara", predicted, final) for predicted, final in pairs]
        report = confusion_report(["pos", "neg", "rare"], [(1, "Sara")], answers)
        row = report["labelers"][0]
        self.assertAlmostEqual(row["median_f1"], 7 / 9, places=10)
        self.assertEqual(row["median_f1_labels"], 2)
        self.assertIn("0.7778", confusion_csv(report))

        empty = confusion_report(["pos", "neg"], [(1, "Sara")], [])
        self.assertIsNone(empty["labelers"][0]["median_f1"])
        self.assertEqual(empty["labelers"][0]["median_f1_labels"], 0)
        rows = list(csv.DictReader(io.StringIO(confusion_csv(empty))))
        self.assertEqual({row["median_f1"] for row in rows}, {"undefined"})


if __name__ == "__main__":
    unittest.main()
