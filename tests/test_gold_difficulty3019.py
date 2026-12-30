"""Gold item difficulty, hand-calculated first.

Four labelers, labels positive/negative/neutral.
A expected positive: pos pos pos neg -> 3/4 = 75.0%, wrong negative=1.
B expected negative: neg pos pos neg -> 2/4 = 50.0%, wrong positive=2.
=C expected neutral: pos pos pos neg -> 0/4 = 0.0%,
wrong positive=3 and negative=1, so =C is the hardest gold task.
D expected positive: assigned to all four, answered by none, so its
rate is undefined (never 0) and it lists after every answered task.
E expected negative: answered positive four times, then withdrawn;
it stays out of the ranking and is counted as withdrawn.
Overall over active gold: answered 12, correct 5, rate 41.7%.
Screen and CSV order, hardest first: =C, B, A, D.
"""

import csv
import io
import json
import unittest

from labelward.importers import parse_csv
from tests.http_helper import HttpDay

LABELERS = ("Lina", "Yara", "Omar", "Mona")
GOLD_CSV = (
    b"external_id,text,expected_label\n"
    b"A,gold a,positive\n"
    b"B,gold b,negative\n"
    b"=C,gold c,neutral\n"
    b"D,gold d,positive\n"
    b"E,gold e,negative\n"
)
ANSWERS = {
    "Lina": {"A": "positive", "B": "negative", "=C": "positive", "E": "positive"},
    "Yara": {"A": "positive", "B": "positive", "=C": "positive", "E": "positive"},
    "Omar": {"A": "positive", "B": "positive", "=C": "positive", "E": "positive"},
    "Mona": {"A": "negative", "B": "negative", "=C": "negative", "E": "positive"},
}


class GoldDifficultyTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        for name in LABELERS:
            status, _, loc = self.day.post_form(
                "/labelers", {"name": name}, "/labelers"
            )
            self.assertEqual(status, 303)
            self.assertNotIn("err=", loc or "")
        task = {
            "id": "R1",
            "data": {"text": "real one", "received_date": "2026-12-20"},
            "annotations": [],
            "predictions": [],
        }
        status, _, loc = self.day.post_multipart(
            "/import",
            {
                "batch_name": "difficulty-batch",
                "format": "label_studio",
                "task_type": "classification",
                "label_set": "positive\nnegative\nneutral",
                "encoding": "utf-8",
                "text_field": "text",
                "image_field": "image",
                "label_from_name": "sentiment",
                "date_field": "received_date",
                "annotator_map": "11=Lina\n12=Yara\n13=Omar\n14=Mona",
                "date_order": "unambiguous",
            },
            "batch_file",
            "real.json",
            json.dumps([task]).encode(),
        )
        self.assertEqual(status, 303)
        self.assertNotIn("err=", loc or "")
        self.batch_id = self.store.list_batches()[0]["id"]
        self.labelers = {e["name"]: e["id"] for e in self.store.list_labelers()}
        result = self.store.import_gold_csv(self.batch_id, GOLD_CSV, "QA lead")
        self.assertEqual(result["added"], 5)
        created = self.store.assign_gold(
            self.batch_id, [self.labelers[name] for name in LABELERS], "QA lead"
        )
        self.assertEqual(created, 20)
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
        e_item = next(
            g["item_id"]
            for g in self.store.list_gold(self.batch_id)
            if g["external_id"] == "E"
        )
        self.store.set_gold_status(
            self.batch_id, e_item, "withdrawn", "QA lead", "answer disputed"
        )

    def tearDown(self) -> None:
        self.day.close()

    def test_difficulty_report_hand_calc(self) -> None:
        report = self.store.gold_difficulty(self.batch_id)
        self.assertEqual(
            [row["external_id"] for row in report["rows"]], ["=C", "B", "A", "D"]
        )
        rows = {row["external_id"]: row for row in report["rows"]}
        self.assertEqual(
            (rows["=C"]["answered"], rows["=C"]["correct"], rows["=C"]["wrong"]),
            (4, 0, 4),
        )
        self.assertEqual(rows["=C"]["rate"], 0.0)
        self.assertEqual(
            rows["=C"]["wrong_answers"],
            [{"label": "positive", "count": 3}, {"label": "negative", "count": 1}],
        )
        self.assertEqual(rows["B"]["rate"], 0.5)
        self.assertEqual(
            rows["B"]["wrong_answers"], [{"label": "positive", "count": 2}]
        )
        self.assertEqual(rows["A"]["rate"], 0.75)
        self.assertEqual((rows["D"]["assigned"], rows["D"]["answered"]), (4, 0))
        self.assertIsNone(rows["D"]["rate"])
        self.assertEqual(report["active_tasks"], 4)
        self.assertEqual(report["answered_tasks"], 3)
        self.assertEqual(report["unanswered_tasks"], 1)
        self.assertEqual(report["withdrawn_tasks"], 1)
        self.assertEqual((report["answered"], report["correct"]), (12, 5))
        self.assertAlmostEqual(report["overall_rate"] or 0, 5 / 12)

    def test_difficulty_screen_and_csv(self) -> None:
        status, page = self.day.get(f"/batch/{self.batch_id}/gold-difficulty")
        self.assertEqual(status, 200)
        self.assertIn("41.7%", page)
        self.assertIn("undefined", page)
        self.assertLess(page.index("=C"), page.index(">B<"))
        self.assertLess(page.index(">B<"), page.index(">A<"))
        self.assertLess(page.index(">A<"), page.index(">D<"))
        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_id}/gold-difficulty.csv"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual([row["task"] for row in rows], ["'=C", "B", "A", "D"])
        self.assertEqual(
            [row["correct_rate_percent"] for row in rows],
            ["0.0", "50.0", "75.0", ""],
        )
        self.assertEqual(rows[0]["wrong_answers"], "positive=3; negative=1")
        self.assertEqual(rows[3]["answered"], "0")
        status, _, _ = self.day.request("GET", "/batch/999999/gold-difficulty.csv")
        self.assertEqual(status, 400)
        status, _ = self.day.get("/batch/999999/gold-difficulty")
        self.assertEqual(status, 404)

    def test_detection_batch_refused_by_name_page_and_csv(self) -> None:
        result = parse_csv("id,text\nD1,img\n", ["positive", "negative"])
        self.assertFalse(result["errors"])
        det_id, _ = self.store.create_batch_from_import(
            "det-batch", "detection", ["positive", "negative"], "csv", result
        )
        status, page = self.day.get(f"/batch/{det_id}/gold-difficulty")
        self.assertEqual(status, 400)
        self.assertIn("classification", page)
        status, raw, _ = self.day.request("GET", f"/batch/{det_id}/gold-difficulty.csv")
        self.assertEqual(status, 400)
        self.assertIn(b"classification", raw)


if __name__ == "__main__":
    unittest.main()
