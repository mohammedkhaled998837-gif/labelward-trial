"""Median gold score per labeler beside the per-labeler scores.

Hand-calculated first, four gold tasks each: Sara 1/4 = 25.0%,
Omar 2/4 = 50.0%, Mona 4/4 = 100.0%, and Nadia assigned but
nothing answered, so her undefined score stays out. Sorted
25/50/100, the median labeler score is 50.0%, weighting every
labeler who answered equally; the pooled rate would be 7/12 =
58.3%. When Karl answers 3/4 = 75.0% the scores sort
25/50/75/100 and the median is (50 + 75) / 2 = 62.5%. Nobody
answered means the median is undefined, never 0, and no pass
bar is set. Distinct from the median gold-task correct rate,
which weights tasks, not labelers.
"""

import csv
import io
import json
import unittest
from fractions import Fraction

from labelward.gold_print import median_labeler_score
from labelward.store_gold_reports import GoldScoreRow
from tests.http_helper import HttpDay

GOLD_CSV = (
    b"external_id,text,expected_label\n"
    b"G1,message one,positive\n"
    b"G2,message two,negative\n"
    b"G3,message three,positive\n"
    b"G4,message four,neutral\n"
)
ANSWERS = {
    "Sara": {"G1": "positive", "G2": "positive", "G3": "negative", "G4": "positive"},
    "Omar": {"G1": "positive", "G2": "negative", "G3": "negative", "G4": "positive"},
    "Mona": {"G1": "positive", "G2": "negative", "G3": "positive", "G4": "neutral"},
    "Karl": {"G1": "positive", "G2": "negative", "G3": "positive", "G4": "positive"},
}


def score_row(name: str, answered: int, correct: int) -> GoldScoreRow:
    return {
        "labeler_id": 1,
        "labeler_name": name,
        "assigned": answered,
        "answered": answered,
        "correct": correct,
        "score": (correct / answered) if answered else None,
    }


class GoldMedianLabelerScoreTest(unittest.TestCase):
    def test_median_weights_labelers_equally_exact(self) -> None:
        scores = [
            score_row("a", 3, 1),
            score_row("b", 3, 2),
            score_row("c", 0, 0),
        ]
        self.assertEqual(median_labeler_score(scores), Fraction(1, 2))
        self.assertIsNone(median_labeler_score([]))
        self.assertIsNone(median_labeler_score([score_row("c", 0, 0)]))

    def test_screen_print_and_csv_show_median(self) -> None:
        day = HttpDay()
        try:
            store = day.store
            for name in (*ANSWERS, "Nadia"):
                status, _, loc = day.post_form("/labelers", {"name": name}, "/labelers")
                self.assertEqual(status, 303)
                self.assertNotIn("err=", loc or "")
            task = {
                "id": "R1",
                "data": {"text": "real one", "received_date": "2026-12-20"},
                "annotations": [],
                "predictions": [],
            }
            status, _, loc = day.post_multipart(
                "/import",
                {
                    "batch_name": "gold-median-labeler-batch",
                    "format": "label_studio",
                    "task_type": "classification",
                    "label_set": "positive\nnegative\nneutral",
                    "encoding": "utf-8",
                    "text_field": "text",
                    "image_field": "image",
                    "label_from_name": "sentiment",
                    "date_field": "received_date",
                    "annotator_map": "11=Sara\n12=Omar",
                    "date_order": "unambiguous",
                },
                "batch_file",
                "real.json",
                json.dumps([task]).encode(),
            )
            self.assertEqual(status, 303)
            self.assertNotIn("err=", loc or "")
            batch_id = store.list_batches()[0]["id"]
            labelers = {e["name"]: e["id"] for e in store.list_labelers()}
            self.assertEqual(
                store.import_gold_csv(batch_id, GOLD_CSV, "QA lead")["added"], 4
            )
            self.assertEqual(
                store.assign_gold(batch_id, list(labelers.values()), "QA lead"), 20
            )

            def answer(name: str) -> None:
                queue = {
                    a["external_id"]: a
                    for a in store.assignments_for_labeler(labelers[name])
                }
                for ext, label in ANSWERS[name].items():
                    status, _, loc = day.post_form(
                        f"/assignment/{queue[ext]['id']}/submit", {"label": label}
                    )
                    self.assertEqual(status, 303, loc)
                    self.assertNotIn("err=", loc or "")

            for name in ("Sara", "Omar", "Mona"):
                answer(name)

            status, page = day.get(f"/batch/{batch_id}/gold")
            self.assertEqual(status, 200)
            self.assertIn("Median labeler gold score 50.0%", page)
            status, sheet = day.get(f"/batch/{batch_id}/gold-print")
            self.assertEqual(status, 200)
            self.assertIn("Median labeler gold score", sheet)
            self.assertIn("50.0%", sheet)
            for path in (
                f"/batch/{batch_id}/gold.csv",
                f"/batch/{batch_id}/gold-print.csv",
            ):
                status, raw = day.get(path)
                self.assertEqual(status, 200)
                rows = list(csv.DictReader(io.StringIO(raw)))
                self.assertTrue(rows)
                self.assertEqual(
                    {row["median_labeler_score_percent"] for row in rows}, {"50.0"}
                )

            answer("Karl")
            status, page = day.get(f"/batch/{batch_id}/gold")
            self.assertEqual(status, 200)
            self.assertIn("Median labeler gold score 62.5%", page)
            status, raw = day.get(f"/batch/{batch_id}/gold.csv")
            self.assertEqual(status, 200)
            rows = list(csv.DictReader(io.StringIO(raw)))
            self.assertEqual(
                {row["median_labeler_score_percent"] for row in rows}, {"62.5"}
            )
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
