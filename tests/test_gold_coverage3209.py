"""Gold coverage per label, hand-calculated first.

Labels positive / negative / =neutral / mixed; 3 labelers.
Gold P1, P2 expected positive; N1 negative; U1 =neutral.
All assigned to all 3 (12 assignments).
Answers: P1 pos/pos/neg (3 answered, 2 correct);
P2 pos only (1 answered, 1 correct);
N1 neg/pos/neg (3 answered, 2 correct);
U1 =neutral/positive (2 answered, 1 correct), then U1 withdrawn.
Coverage after withdrawal: active gold 3, withdrawn 1.
positive: active 2, share 66.7%, assigned 6, answered 4,
correct 3, wrong 1, rate 75.0%.
negative: active 1, share 33.3%, assigned 3, answered 3,
correct 2, wrong 1, rate 66.7%.
=neutral: active 0, withdrawn 1, share 0.0%, answered 0
(withdrawn answers excluded), rate undefined.
mixed: active 0, withdrawn 0, rate undefined.
Covered 2/4 = 50.0%; uncovered =neutral, mixed.
Totals assigned 9, answered 7, correct 5, rate 71.4%.
Rows gaps first: =neutral, mixed, negative, positive.
Restore U1: =neutral active 1, share 25.0%, answered 2,
correct 1, rate 50.0%; covered 3/4 = 75.0%, uncovered mixed;
totals answered 9, correct 6, 66.7%.
No gold at all: covered 0/4 = 0.0%, share/rate undefined.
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


class GoldCoverageTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        for name in LABELERS:
            self.store.add_labeler(name)
        result = parse_csv("id,text\nR1,real one\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "=coverage-batch", "classification", LABELS, "csv", result
        )
        assert batch_id is not None
        self.batch_id = batch_id
        self.labelers = {e["name"]: e["id"] for e in self.store.list_labelers()}
        added = self.store.import_gold_csv(self.batch_id, GOLD_CSV, "QA lead")
        self.assertEqual(added["added"], 4)
        created = self.store.assign_gold(
            self.batch_id, [self.labelers[name] for name in LABELERS], "QA lead"
        )
        self.assertEqual(created, 12)
        for name, by_ext in ANSWERS.items():
            queue = {
                a["external_id"]: a
                for a in self.store.assignments_for_labeler(self.labelers[name])
            }
            for ext, label in by_ext.items():
                status, _, loc = self.day.post_form(
                    f"/assignment/{queue[ext]['id']}/submit", {"label": label}
                )
                self.assertEqual(status, 303, loc)
                self.assertNotIn("err=", loc or "")
        self.u1_item = next(
            g["item_id"]
            for g in self.store.list_gold(self.batch_id)
            if g["external_id"] == "U1"
        )
        self.store.set_gold_status(
            self.batch_id, self.u1_item, "withdrawn", "QA lead", "answer disputed"
        )

    def tearDown(self) -> None:
        self.day.close()

    def test_coverage_report_hand_calc(self) -> None:
        report = self.store.gold_coverage(self.batch_id)
        self.assertEqual(
            [row["label"] for row in report["rows"]],
            ["=neutral", "mixed", "negative", "positive"],
        )
        rows = {row["label"]: row for row in report["rows"]}
        pos = rows["positive"]
        self.assertEqual(
            (
                pos["active_tasks"],
                pos["withdrawn_tasks"],
                pos["assigned"],
                pos["answered"],
                pos["correct"],
                pos["wrong"],
            ),
            (2, 0, 6, 4, 3, 1),
        )
        self.assertAlmostEqual(pos["share"] or 0, 2 / 3)
        self.assertAlmostEqual(pos["rate"] or 0, 0.75)
        self.assertTrue(pos["covered"])
        neg = rows["negative"]
        self.assertEqual(
            (neg["active_tasks"], neg["assigned"], neg["answered"], neg["correct"]),
            (1, 3, 3, 2),
        )
        self.assertAlmostEqual(neg["share"] or 0, 1 / 3)
        self.assertAlmostEqual(neg["rate"] or 0, 2 / 3)
        neu = rows["=neutral"]
        self.assertEqual(
            (neu["active_tasks"], neu["withdrawn_tasks"], neu["assigned"]),
            (0, 1, 0),
        )
        self.assertEqual((neu["answered"], neu["correct"]), (0, 0))
        self.assertEqual(neu["share"], 0.0)
        self.assertIsNone(neu["rate"])
        self.assertFalse(neu["covered"])
        self.assertIsNone(rows["mixed"]["rate"])
        self.assertEqual(report["labels_total"], 4)
        self.assertEqual(report["labels_covered"], 2)
        self.assertEqual(report["uncovered_labels"], ["=neutral", "mixed"])
        self.assertAlmostEqual(report["coverage_rate"] or 0, 0.5)
        self.assertEqual(report["active_tasks"], 3)
        self.assertEqual(report["withdrawn_tasks"], 1)
        self.assertEqual(
            (report["assigned"], report["answered"], report["correct"]), (9, 7, 5)
        )
        self.assertAlmostEqual(report["overall_rate"] or 0, 5 / 7)

    def test_coverage_screen_and_csv(self) -> None:
        status, page = self.day.get(f"/batch/{self.batch_id}/gold-coverage")
        self.assertEqual(status, 200)
        self.assertIn("50.0%", page)
        self.assertIn("66.7%", page)
        self.assertIn("undefined", page)
        self.assertIn("=neutral", page)
        self.assertIn("mixed", page)
        self.assertLess(page.index("=neutral"), page.index(">mixed<"))
        self.assertLess(page.index(">mixed<"), page.index(">negative<"))
        self.assertLess(page.index(">negative<"), page.index(">positive<"))
        status, gold_page = self.day.get(f"/batch/{self.batch_id}/gold")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{self.batch_id}/gold-coverage", gold_page)
        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_id}/gold-coverage.csv"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual(
            [row["label"] for row in rows],
            ["'=neutral", "mixed", "negative", "positive"],
        )
        self.assertEqual(rows[0]["batch"], "'=coverage-batch")
        self.assertEqual(
            [row["share_percent"] for row in rows], ["0.0", "0.0", "33.3", "66.7"]
        )
        self.assertEqual(
            [row["correct_rate_percent"] for row in rows], ["", "", "66.7", "75.0"]
        )
        self.assertEqual([row["covered"] for row in rows], ["no", "no", "yes", "yes"])
        status, _, _ = self.day.request("GET", "/batch/999999/gold-coverage.csv")
        self.assertEqual(status, 400)
        status, _ = self.day.get("/batch/999999/gold-coverage")
        self.assertEqual(status, 404)

    def test_restore_covers_label_again(self) -> None:
        self.store.set_gold_status(
            self.batch_id, self.u1_item, "active", "QA lead", "answer confirmed"
        )
        report = self.store.gold_coverage(self.batch_id)
        rows = {row["label"]: row for row in report["rows"]}
        neu = rows["=neutral"]
        self.assertEqual(
            (neu["active_tasks"], neu["withdrawn_tasks"], neu["answered"]),
            (1, 0, 2),
        )
        self.assertEqual(neu["correct"], 1)
        self.assertAlmostEqual(neu["share"] or 0, 0.25)
        self.assertAlmostEqual(neu["rate"] or 0, 0.5)
        self.assertEqual(report["labels_covered"], 3)
        self.assertEqual(report["uncovered_labels"], ["mixed"])
        self.assertAlmostEqual(report["coverage_rate"] or 0, 0.75)
        self.assertEqual((report["answered"], report["correct"]), (9, 6))
        self.assertAlmostEqual(report["overall_rate"] or 0, 6 / 9)

    def test_no_gold_and_detection_refused(self) -> None:
        result = parse_csv("id,text\nR9,real nine\n", LABELS)
        self.assertFalse(result["errors"])
        empty_id, _ = self.store.create_batch_from_import(
            "empty-gold-batch", "classification", LABELS, "csv", result
        )
        assert empty_id is not None
        report = self.store.gold_coverage(empty_id)
        self.assertEqual(report["labels_covered"], 0)
        self.assertEqual(report["coverage_rate"], 0.0)
        self.assertEqual(report["uncovered_labels"], LABELS)
        self.assertTrue(all(row["share"] is None for row in report["rows"]))
        self.assertTrue(all(row["rate"] is None for row in report["rows"]))
        self.assertIsNone(report["overall_rate"])
        status, page = self.day.get(f"/batch/{empty_id}/gold-coverage")
        self.assertEqual(status, 200)
        self.assertIn("0.0%", page)
        self.assertIn("undefined", page)
        det_result = parse_csv("id,text\nD1,img\n", ["positive", "negative"])
        self.assertFalse(det_result["errors"])
        det_id, _ = self.store.create_batch_from_import(
            "det-batch", "detection", ["positive", "negative"], "csv", det_result
        )
        status, page = self.day.get(f"/batch/{det_id}/gold-coverage")
        self.assertEqual(status, 400)
        self.assertIn("classification", page)
        status, raw, _ = self.day.request("GET", f"/batch/{det_id}/gold-coverage.csv")
        self.assertEqual(status, 400)
        self.assertIn(b"classification", raw)


if __name__ == "__main__":
    unittest.main()
