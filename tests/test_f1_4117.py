"""Per-label F1 and macro F1 in the confusion report (sheet 4117).

Hand-calculated on the sheet2931 fixture first: Sara precision/recall
positive 1/3,1/2 -> F1 2*(1/6)/(5/6)=0.4; negative 1,2/3 -> 0.8;
neutral 0,0 -> 0.0 (both denominators nonzero, never correct);
mixed undefined/undefined -> F1 undefined, never 0.
Sara macro F1 = (0.4+0.8+0.0)/3 = 0.4 over 3 defined labels.
Omar positive 2/3,1 -> 0.8; negative 1,2/3 -> 0.8; neutral 1,1 -> 1;
macro = 2.6/3 = 0.8667 over 3 defined labels.
Source: scikit-learn f1_score, F1 = 2PR/(P+R).
"""

import csv
import io
import unittest

from labelward.confusion import confusion_report
from tests.test_confusion2931 import ConfusionTest


class F1Test(ConfusionTest):
    def test_f1_screen_print_csv(self) -> None:
        report = self.store.confusion_matrices(self.batch_id)
        rows = {r["labeler_name"]: r for r in report["labelers"]}
        sara = {p["label"]: p for p in rows["Sara"]["per_label"]}
        self.assertAlmostEqual(sara["positive"]["f1"], 0.4)
        self.assertAlmostEqual(sara["negative"]["f1"], 0.8)
        self.assertEqual(sara["neutral"]["f1"], 0.0)
        self.assertIsNone(sara["mixed"]["f1"])
        self.assertAlmostEqual(rows["Sara"]["macro_f1"], 0.4)
        self.assertEqual(rows["Sara"]["macro_f1_labels"], 3)
        self.assertAlmostEqual(rows["Omar"]["macro_f1"], 2.6 / 3)
        self.assertEqual(rows["Omar"]["macro_f1_labels"], 3)

        status, page = self.day.get(f"/batch/{self.batch_id}/confusion")
        self.assertEqual(status, 200)
        self.assertIn("F1", page)
        self.assertIn("0.4000", page)
        self.assertIn("macro F1 0.8667 over 3 label(s)", page)

        status, printed = self.day.get(f"/batch/{self.batch_id}/confusion/print")
        self.assertEqual(status, 200)
        self.assertIn("macro F1 0.4000 over 3 label(s)", printed)

        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_id}/confusion.csv"
        )
        self.assertEqual(status, 200)
        csv_rows = list(csv.DictReader(io.StringIO(raw.decode())))
        sara_pos = next(
            r for r in csv_rows if r["labeler"] == "Sara" and r["label"] == "positive"
        )
        self.assertEqual(sara_pos["f1"], "0.4000")
        self.assertEqual(sara_pos["macro_f1"], "0.4000")
        self.assertEqual(sara_pos["macro_f1_labels"], "3")
        sara_mixed = next(
            r for r in csv_rows if r["labeler"] == "Sara" and r["label"] == "mixed"
        )
        self.assertEqual(sara_mixed["f1"], "undefined")

    def test_one_sided_labels_score_zero_and_stay_in_macro(self) -> None:
        # Hand case (sheet 4133, review 4125): answers
        # (predicted, final) = (neg,pos), (neg,neg), (rare,neg).
        # pos: TP0 FP0 FN1 -> F1 0/(0+0+1) = 0.0 (never predicted,
        # support 1). neg: TP1 FP1 FN1 -> F1 2/(2+1+1) = 0.5.
        # rare: TP0 FP1 FN0 -> F1 0/(0+1+0) = 0.0 (predicted once,
        # no support). Macro = (0+0.5+0)/3 = 0.1667 over 3 labels;
        # one-sided labels must not drop out of the denominator.
        report = confusion_report(
            ["pos", "neg", "rare"],
            [(1, "Solo")],
            [
                (1, "Solo", "neg", "pos"),
                (1, "Solo", "neg", "neg"),
                (1, "Solo", "rare", "neg"),
            ],
        )
        row = report["labelers"][0]
        per = {p["label"]: p for p in row["per_label"]}
        self.assertEqual(per["pos"]["f1"], 0.0)
        self.assertEqual(per["neg"]["f1"], 0.5)
        self.assertEqual(per["rare"]["f1"], 0.0)
        self.assertAlmostEqual(row["macro_f1"], 0.5 / 3)
        self.assertEqual(row["macro_f1_labels"], 3)


if __name__ == "__main__":
    unittest.main()
