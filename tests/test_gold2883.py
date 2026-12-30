"""Gold known-answer tasks, hand-calculated first.

Real batch: 4 tasks double-labeled Sara/Omar, agree 3/4 = 0.75.
Gold: G1..G4 expected positive,negative,positive,neutral.
Sara answers positive,negative,negative,neutral -> 3/4 = 75%.
Omar answers positive,positive,negative,negative -> 1/4 = 25%.
Gold never enters agreement (compared stays 4) or delivery
(4 finals delivered, 0 excluded, no gold id in the file).
Withdrawing G4 (both answered neutral/negative): Sara 2/3, Omar 1/3.
Restoring G4 returns 3/4 and 1/4.
A gold file with an unknown expected label, a duplicate id and a
blank expected label imports 0 gold and names every line.
"""

import csv
import io
import json
import unittest

from labelward.store_common import StoreError
from tests.http_helper import HttpDay


def annotation(no: int, labeler: int, label: str) -> dict[str, object]:
    return {
        "id": no * 100 + labeler,
        "result": [
            {
                "id": f"r{no}-{labeler}",
                "from_name": "sentiment",
                "to_name": "text",
                "type": "choices",
                "value": {"choices": [label]},
            }
        ],
        "was_cancelled": False,
        "completed_by": labeler,
    }


REAL = {
    "R1": ("positive", "positive"),
    "R2": ("negative", "negative"),
    "R3": ("positive", "negative"),
    "R4": ("neutral", "neutral"),
}
GOLD_CSV = (
    b"external_id,text,expected_label\n"
    b"G1,message one,positive\n"
    b"G2,message two,negative\n"
    b"G3,message three,positive\n"
    b"G4,message four,neutral\n"
)


class GoldTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        for name in ("Sara", "Omar"):
            status, _, loc = self.day.post_form(
                "/labelers", {"name": name}, "/labelers"
            )
            self.assertEqual(status, 303)
            self.assertNotIn("err=", loc or "")
        tasks = []
        for no, (ext, (a, b)) in enumerate(REAL.items(), start=1):
            tasks.append(
                {
                    "id": ext,
                    "data": {"text": f"real {ext}", "received_date": "2026-12-20"},
                    "annotations": [annotation(no, 11, a), annotation(no, 12, b)],
                    "predictions": [],
                }
            )
        status, _, loc = self.day.post_multipart(
            "/import",
            {
                "batch_name": "week-batch",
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
            json.dumps(tasks).encode(),
        )
        self.assertEqual(status, 303)
        self.assertNotIn("err=", loc or "")
        self.batch_id = self.store.list_batches()[0]["id"]
        self.labelers = {e["name"]: e["id"] for e in self.store.list_labelers()}

    def tearDown(self) -> None:
        self.day.close()

    def answer_gold(self) -> None:
        answers = {
            "Sara": {
                "G1": "positive",
                "G2": "negative",
                "G3": "negative",
                "G4": "neutral",
            },
            "Omar": {
                "G1": "positive",
                "G2": "positive",
                "G3": "negative",
                "G4": "negative",
            },
        }
        for name, by_ext in answers.items():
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

    def test_gold_week_counts(self) -> None:
        store, batch_id = self.store, self.batch_id
        before = store.quality(batch_id)
        self.assertEqual(before["raw_compared"], 4)
        self.assertAlmostEqual(before["raw_agreement"] or 0, 0.75)

        result = store.import_gold_csv(batch_id, GOLD_CSV, "QA lead")
        self.assertEqual(result["added"], 4)
        created = store.assign_gold(
            batch_id, [self.labelers["Sara"], self.labelers["Omar"]], "QA lead"
        )
        self.assertEqual(created, 8)
        # Hidden: labeler queue carries no gold marker or expected label.
        status, queue_page = self.day.get(f"/labeler/{self.labelers['Sara']}")
        self.assertEqual(status, 200)
        self.assertIn("G1", queue_page)
        self.assertNotIn("expected", queue_page.lower())
        self.assertNotIn("known-answer", queue_page.lower())
        self.answer_gold()

        scores = {s["labeler_name"]: s for s in store.gold_scores(batch_id)}
        self.assertEqual(
            (
                scores["Sara"]["assigned"],
                scores["Sara"]["answered"],
                scores["Sara"]["correct"],
            ),
            (4, 4, 3),
        )
        self.assertAlmostEqual(scores["Sara"]["score"] or 0, 0.75)
        self.assertEqual(scores["Omar"]["correct"], 1)
        self.assertAlmostEqual(scores["Omar"]["score"] or 0, 0.25)

        after = store.quality(batch_id)
        self.assertEqual(after["raw_compared"], 4)
        self.assertAlmostEqual(after["raw_agreement"] or 0, 0.75)
        self.assertEqual(after["items_total"], 4)
        self.assertEqual(store.get_batch(batch_id)["item_count"], 4)

        # Adjudicate R3, deliver: 4 finals, gold absent.
        items = {i["external_id"]: i for i in store.list_items(batch_id)}
        self.assertEqual(sorted(items), ["R1", "R2", "R3", "R4"])
        status, _, loc = self.day.post_form(
            f"/item/{items['R3']['id']}/adjudicate",
            {"final_label": "positive", "reason": "review", "adjudicator": "QA lead"},
            f"/item/{items['R3']['id']}",
        )
        self.assertEqual(status, 303, loc)
        status, _, loc = self.day.post_form(
            f"/batch/{batch_id}/deliver",
            {"format": "csv", "created_by": "QA lead"},
            f"/batch/{batch_id}/deliver",
        )
        self.assertEqual(status, 303, loc)
        delivery = store.list_deliveries(batch_id)[-1]
        self.assertEqual(
            (delivery["delivered_count"], delivery["excluded_count"]), (4, 0)
        )
        content = store.get_delivery(delivery["id"])["content"].decode()
        for ext in ("G1", "G2", "G3", "G4"):
            self.assertNotIn(ext, content)

        # Screen + export.
        status, page = self.day.get(f"/batch/{batch_id}/gold")
        self.assertEqual(status, 200)
        self.assertIn("Sara", page)
        self.assertIn("3/4", page)
        self.assertIn("75", page)
        status, raw, _ = self.day.request("GET", f"/batch/{batch_id}/gold.csv")
        self.assertEqual(status, 200)
        rows = {r["labeler"]: r for r in csv.DictReader(io.StringIO(raw.decode()))}
        self.assertEqual(rows["Sara"]["correct"], "3")
        self.assertEqual(rows["Omar"]["score_percent"], "25.0")

        # Withdraw G4 from screen: Sara 2/3, Omar 1/3; restore returns.
        gold = {g["external_id"]: g for g in store.list_gold(batch_id)}
        status, _, loc = self.day.post_form(
            f"/batch/{batch_id}/gold/{gold['G4']['item_id']}/withdraw",
            {"actor": "QA lead", "reason": "answer disputed"},
            f"/batch/{batch_id}/gold",
        )
        self.assertEqual(status, 303, loc)
        self.assertNotIn("err=", loc or "")
        scores = {s["labeler_name"]: s for s in store.gold_scores(batch_id)}
        self.assertEqual(
            (scores["Sara"]["correct"], scores["Sara"]["answered"]), (2, 3)
        )
        self.assertEqual(
            (scores["Omar"]["correct"], scores["Omar"]["answered"]), (1, 3)
        )
        status, _, loc = self.day.post_form(
            f"/batch/{batch_id}/gold/{gold['G4']['item_id']}/restore",
            {"actor": "QA lead", "reason": "answer confirmed"},
            f"/batch/{batch_id}/gold",
        )
        self.assertEqual(status, 303, loc)
        scores = {s["labeler_name"]: s for s in store.gold_scores(batch_id)}
        self.assertEqual(scores["Sara"]["correct"], 3)

    def test_bad_gold_file_imports_nothing(self) -> None:
        bad = (
            b"external_id,text,expected_label\n"
            b"G1,one,positive\n"
            b"G1,two,negative\n"
            b"G2,three,maybe\n"
            b"G3,four,\n"
            b"R1,five,positive\n"
        )
        with self.assertRaises(StoreError) as ctx:
            self.store.import_gold_csv(self.batch_id, bad, "QA lead")
        message = str(ctx.exception)
        self.assertIn("0 gold", message)
        for line in ("line 3", "line 4", "line 5", "line 6"):
            self.assertIn(line, message)
        self.assertEqual(self.store.list_gold(self.batch_id), [])

    def test_unanswered_score_undefined(self) -> None:
        self.store.import_gold_csv(self.batch_id, GOLD_CSV, "QA lead")
        self.store.assign_gold(self.batch_id, [self.labelers["Sara"]], "QA lead")
        scores = {s["labeler_name"]: s for s in self.store.gold_scores(self.batch_id)}
        self.assertEqual(scores["Sara"]["assigned"], 4)
        self.assertEqual(scores["Sara"]["answered"], 0)
        self.assertIsNone(scores["Sara"]["score"])


if __name__ == "__main__":
    unittest.main()
