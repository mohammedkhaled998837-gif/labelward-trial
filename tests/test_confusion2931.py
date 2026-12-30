"""Per-labeler confusion matrix against final labels.

Hand-calculated first (sheet 2931): labels positive/negative/
neutral/mixed, 6 tasks. Sara pos,pos,neg,neutral,pos,neg; Omar
pos,neg,neg,pos,neutral,pos; finals pos,neg,neg,pos,neutral,neg.
Sara matrix (rows final, cols predicted pos/neg/neu/mixed):
pos[1,0,1,0] neg[1,2,0,0] neutral[1,0,0,0] mixed[0,0,0,0];
compared 6, correct 3, accuracy 0.5; precision 1/3, 1, 0,
undefined; recall 1/2, 2/3, 0, undefined.
Omar matrix pos[2,0,0,0] neg[1,2,0,0] neutral[0,0,1,0];
compared 6, correct 5; precision 2/3, 1, 1, undefined;
recall 1, 2/3, 1, undefined. Undefined is never shown as 0.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from labelward.store_common import StoreError
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral", "mixed"]
SARA = ["positive", "positive", "negative", "neutral", "positive", "negative"]
OMAR = ["positive", "negative", "negative", "positive", "neutral", "positive"]
FINALS = ["positive", "negative", "negative", "positive", "neutral", "negative"]


class ConfusionTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        sara, _ = self.store.add_labeler("Sara")
        omar, _ = self.store.add_labeler("Omar")
        lines = ["id,text"] + [f"T{i},message {i}" for i in range(1, 7)]
        result = parse_csv("\n".join(lines) + "\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "confusion-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        self.store.assign_batch(batch_id, [sara["id"], omar["id"]], 6)
        by_key = {}
        for labeler in (sara, omar):
            for a in self.store.assignments_for_labeler(labeler["id"]):
                by_key[(a["external_id"], labeler["name"])] = a
        for i in range(6):
            ext = f"T{i + 1}"
            for name, answers in (("Sara", SARA), ("Omar", OMAR)):
                self.store.submit(
                    by_key[(ext, name)]["id"],
                    [{"label": answers[i], "bbox": None, "coord": None}],
                )
        items = {i["external_id"]: i for i in self.store.list_items(batch_id)}
        for i, final in enumerate(FINALS):
            if SARA[i] != OMAR[i]:
                self.store.adjudicate(
                    items[f"T{i + 1}"]["id"],
                    [{"label": final, "bbox": None, "coord": None}],
                    "Lead decision.",
                    "QA lead",
                )

    def tearDown(self) -> None:
        self.day.close()

    def test_matrix_precision_recall_screen_and_csv(self) -> None:
        day, batch_id, store = self.day, self.batch_id, self.store
        _, batch_page = day.get(f"/batch/{batch_id}")
        self.assertIn(f"/batch/{batch_id}/confusion", batch_page)

        report = store.confusion_matrices(batch_id)
        self.assertEqual(report["labels"], LABELS)
        rows = {r["labeler_name"]: r for r in report["labelers"]}
        sara = rows["Sara"]
        self.assertEqual((sara["compared"], sara["correct"]), (6, 3))
        self.assertAlmostEqual(sara["accuracy"], 0.5)
        self.assertEqual(
            sara["matrix"],
            {
                "positive": {"positive": 1, "negative": 0, "neutral": 1, "mixed": 0},
                "negative": {"positive": 1, "negative": 2, "neutral": 0, "mixed": 0},
                "neutral": {"positive": 1, "negative": 0, "neutral": 0, "mixed": 0},
                "mixed": {"positive": 0, "negative": 0, "neutral": 0, "mixed": 0},
            },
        )
        per = {p["label"]: p for p in sara["per_label"]}
        self.assertAlmostEqual(per["positive"]["precision"], 1 / 3)
        self.assertAlmostEqual(per["positive"]["recall"], 1 / 2)
        self.assertEqual(per["negative"]["precision"], 1.0)
        self.assertAlmostEqual(per["negative"]["recall"], 2 / 3)
        self.assertEqual(per["neutral"]["precision"], 0.0)
        self.assertEqual(per["neutral"]["recall"], 0.0)
        self.assertIsNone(per["mixed"]["precision"])
        self.assertIsNone(per["mixed"]["recall"])
        self.assertEqual(
            (per["positive"]["support"], per["positive"]["predicted"]), (2, 3)
        )
        omar = rows["Omar"]
        self.assertEqual((omar["compared"], omar["correct"]), (6, 5))
        oper = {p["label"]: p for p in omar["per_label"]}
        self.assertAlmostEqual(oper["positive"]["precision"], 2 / 3)
        self.assertEqual(oper["positive"]["recall"], 1.0)
        self.assertEqual(oper["neutral"]["precision"], 1.0)
        self.assertIsNone(oper["mixed"]["precision"])

        status, page = day.get(f"/batch/{batch_id}/confusion")
        self.assertEqual(status, 200)
        self.assertIn("Sara", page)
        self.assertIn("0.3333", page)
        self.assertIn("undefined", page)
        self.assertIn(f"/batch/{batch_id}/confusion.csv", page)

        status, raw, _ = day.request("GET", f"/batch/{batch_id}/confusion.csv")
        self.assertEqual(status, 200)
        csv_rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual(len(csv_rows), 8)
        sara_pos = next(
            r for r in csv_rows if r["labeler"] == "Sara" and r["label"] == "positive"
        )
        self.assertEqual(sara_pos["precision"], "0.3333")
        self.assertEqual(sara_pos["recall"], "0.5000")
        self.assertEqual(sara_pos["predicted_positive"], "1")
        self.assertEqual(sara_pos["predicted_neutral"], "1")
        sara_mixed = next(
            r for r in csv_rows if r["labeler"] == "Sara" and r["label"] == "mixed"
        )
        self.assertEqual(sara_mixed["precision"], "undefined")
        self.assertEqual(sara_mixed["recall"], "undefined")

    def test_detection_batch_refused_by_name(self) -> None:
        result = parse_csv("id,text\nD1,one\n", LABELS)
        batch_id, _ = self.store.create_batch_from_import(
            "boxes", "detection", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        with self.assertRaises(StoreError) as ctx:
            self.store.confusion_matrices(batch_id)
        self.assertIn("detection", str(ctx.exception))
        status, raw, _ = self.day.request("GET", f"/batch/{batch_id}/confusion.csv")
        self.assertEqual(status, 400)
        self.assertIn("detection", raw.decode())


if __name__ == "__main__":
    unittest.main()
