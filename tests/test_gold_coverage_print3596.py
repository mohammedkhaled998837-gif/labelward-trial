"""Printable gold-coverage sheet, hand-calculated first.

Same fixture numbers as the coverage screen (3209): labels
positive / negative / =neutral / mixed, gold P1+P2 positive,
N1 negative, U1 =neutral withdrawn after answers.
Covered 2/4 = 50.0%; uncovered =neutral, mixed; active 3,
withdrawn 1; answered 7, correct 5, overall 71.4%.
positive share 66.7% rate 75.0%; negative 33.3% / 66.7%;
=neutral share 0.0%, rate undefined; mixed undefined.
Rows gaps first: =neutral, mixed, negative, positive.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "=neutral", "mixed"]
LABELERS = ("Lina", "Yara", "Omar")
GOLD_CSV = (
    b"external_id,text,expected_label\n"
    b"P1,gold p1,positive\n"
    b"P2,gold p2,positive\n"
    b"N1,gold n1,negative\n"
    b"U1,gold u1,=neutral\n"
)
ANSWERS = {
    "Lina": {"P1": "positive", "P2": "positive", "N1": "negative", "U1": "=neutral"},
    "Yara": {"P1": "positive", "N1": "positive", "U1": "positive"},
    "Omar": {"P1": "negative", "N1": "negative"},
}


class GoldCoveragePrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        for name in LABELERS:
            self.store.add_labeler(name)
        result = parse_csv("id,text\nR1,real one\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "=coverage <batch>", "classification", LABELS, "csv", result
        )
        assert batch_id is not None
        self.batch_id = batch_id
        self.labelers = {e["name"]: e["id"] for e in self.store.list_labelers()}
        self.store.import_gold_csv(batch_id, GOLD_CSV, "QA lead")
        self.store.assign_gold(
            batch_id, [self.labelers[name] for name in LABELERS], "QA lead"
        )
        for name, by_ext in ANSWERS.items():
            queue = {
                a["external_id"]: a
                for a in self.store.assignments_for_labeler(self.labelers[name])
            }
            for ext, label in by_ext.items():
                self.store.submit(queue[ext]["id"], [{"label": label}])
        u1 = next(
            g["item_id"]
            for g in self.store.list_gold(batch_id)
            if g["external_id"] == "U1"
        )
        self.store.set_gold_status(
            batch_id, u1, "withdrawn", "QA lead", "answer disputed"
        )

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_sheet_same_numbers_as_screen_and_csv(self) -> None:
        day, batch_id = self.day, self.batch_id
        status, page = day.get(f"/batch/{batch_id}/gold-coverage")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{batch_id}/gold-coverage/print", page)
        status, sheet = day.get(f"/batch/{batch_id}/gold-coverage/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable gold coverage", sheet)
        self.assertIn("=coverage &lt;batch&gt;", sheet)
        self.assertNotIn("<batch>", sheet)
        self.assertIn("2 of 4", sheet)
        self.assertIn("50.0%", sheet)
        self.assertIn("=neutral, mixed", sheet)
        self.assertIn("5 correct of 7 answered", sheet)
        self.assertIn("71.4%", sheet)
        for needle in ("66.7%", "75.0%", "33.3%", "0.0%", "undefined"):
            self.assertIn(needle, sheet)
        # Gaps first: =neutral row before positive row.
        self.assertLess(sheet.index("=neutral"), sheet.rindex("positive"))
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by / date", sheet)
        self.assertIn("Reviewed by / date", sheet)
        status, raw = day.get(f"/batch/{batch_id}/gold-coverage.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertEqual(rows[0]["label"], "'=neutral")

    def test_no_gold_and_unknown(self) -> None:
        result = parse_csv("id,text\nE1,one\n", LABELS)
        empty_id, _ = self.store.create_batch_from_import(
            "no-gold", "classification", LABELS, "csv", result
        )
        assert empty_id is not None
        status, sheet = self.day.get(f"/batch/{empty_id}/gold-coverage/print")
        self.assertEqual(status, 200)
        self.assertIn("0 of 4", sheet)
        self.assertIn("undefined", sheet)
        self.assertNotIn("<form", sheet)
        status, _ = self.day.get("/batch/999999/gold-coverage/print")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
