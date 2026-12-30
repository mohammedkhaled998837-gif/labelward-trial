"""Agreed five survive backup/restore, hand-calculated first.

One database holds the five agreed items together:
1. IoU: Sara car[0,0,10,10], car[20,20,10,10], dog[40,40,10,10];
   Omar car[5,0,10,10], car[20,20,10,10], cat[40,40,10,10].
   IoU 50/150=1/3 and 1; threshold 0.3: matched 2, mean 2/3,
   missing 1 (dog), extra 1 (cat).
2. Spans: exact 1, partial pairs 2, partial credit 16/21,
   credited rate 37/84 = 0.4405.
3. Gold G1..G4 expected positive/negative/positive/neutral;
   Sara answers pos/neg/neg/neu = 3/4, Omar pos/pos/neg/neg = 1/4.
4. Review sample over 4 agreed finals: size 2, seed 7, 95%;
   verdicts 1 correct + 1 error: rate 1/2 = 0.5, Wilson 95%
   interval about [0.0945, 0.9055].
5. Wages EGP 2dp: Sara 37.5 x 120.00 = 4500.00;
   Omar 32.25 x 95.50 = 3079.875 -> 3079.88; total 7579.88.

After create_backup + restore_backup to a separate copy, opening
the restored copy must recompute every number above unchanged, and
the manifest counts must name gold_tasks 4, review_samples 1,
review_sample_items 2, wage_statements 1, wage_entries 2.
"""

import json
import os
import tempfile
import unittest

from labelward.importers import parse_coco, parse_label_studio
from labelward.store import Store


def span(label: str, start: int, end: int) -> dict[str, object]:
    return {
        "type": "labels",
        "value": {"labels": [label], "start": start, "end": end, "text": "x"},
    }


def ann(name: str, spans: list[dict[str, object]]) -> dict[str, object]:
    return {"completed_by_name": name, "result": spans}


SPAN_TASKS = [
    {
        "id": 1,
        "data": {"text": "0123456789abcdefghij"},
        "annotations": [
            ann("Sara", [span("positive", 0, 5), span("negative", 10, 15)]),
            ann("Omar", [span("positive", 0, 5), span("negative", 12, 17)]),
        ],
    },
    {
        "id": 2,
        "data": {"text": "0123456789abcdefghijklmnop"},
        "annotations": [
            ann("Sara", [span("positive", 0, 4), span("positive", 20, 24)]),
            ann("Omar", [span("positive", 2, 6), span("negative", 20, 24)]),
        ],
    },
]

COCO = {
    "images": [{"id": 1, "file_name": "scene.jpg", "width": 100, "height": 100}],
    "categories": [
        {"id": 1, "name": "car"},
        {"id": 2, "name": "dog"},
        {"id": 3, "name": "cat"},
    ],
    "annotations": [
        {"id": 1, "image_id": 1, "category_id": 1, "bbox": [0, 0, 10, 10]},
        {"id": 2, "image_id": 1, "category_id": 1, "bbox": [20, 20, 10, 10]},
        {"id": 3, "image_id": 1, "category_id": 2, "bbox": [40, 40, 10, 10]},
    ],
}


def choice(no: int, who: int, label: str) -> dict[str, object]:
    return {
        "id": no * 100 + who,
        "result": [
            {
                "id": f"r{no}-{who}",
                "from_name": "sentiment",
                "to_name": "text",
                "type": "choices",
                "value": {"choices": [label]},
            }
        ],
        "was_cancelled": False,
        "completed_by": who,
    }


class WeekFiveBackupTest(unittest.TestCase):
    def build(self, store: Store) -> dict[str, int]:
        sara, _ = store.add_labeler("Sara")
        omar, _ = store.add_labeler("Omar")

        # 1. IoU detection batch.
        coco_id, _ = store.create_batch_from_import(
            "boxes",
            "detection",
            None,
            "coco",
            parse_coco(json.dumps(COCO), existing_annotator="Sara"),
            box_coord="pixels",
        )
        assert coco_id is not None
        store.assign_batch(coco_id, [sara["id"], omar["id"]], 1)
        for assignment in store.assignments_for_labeler(omar["id"]):
            if assignment["batch_id"] == coco_id:
                store.submit(
                    assignment["id"],
                    [
                        {"label": "car", "bbox": [5, 0, 10, 10], "coord": "pixels"},
                        {"label": "car", "bbox": [20, 20, 10, 10], "coord": "pixels"},
                        {"label": "cat", "bbox": [40, 40, 10, 10], "coord": "pixels"},
                    ],
                )

        # 2. Span batch.
        span_id, _ = store.create_batch_from_import(
            "spans",
            "classification",
            ["positive", "negative"],
            "label_studio",
            parse_label_studio(json.dumps(SPAN_TASKS), ["positive", "negative"]),
        )
        assert span_id is not None

        # 3+4. Classification batch: 4 agreed finals, gold, sample.
        tasks = [
            {
                "id": f"R{no}",
                "data": {"text": f"real {no}"},
                "annotations": [choice(no, 11, "positive"), choice(no, 12, "positive")],
                "predictions": [],
            }
            for no in range(1, 5)
        ]
        class_id, _ = store.create_batch_from_import(
            "week",
            "classification",
            ["positive", "negative", "neutral"],
            "label_studio",
            parse_label_studio(
                json.dumps(tasks),
                ["positive", "negative", "neutral"],
                annotator_map={"11": "Sara", "12": "Omar"},
                label_from_name="sentiment",
            ),
        )
        assert class_id is not None
        expected = {
            "G1": "positive",
            "G2": "negative",
            "G3": "positive",
            "G4": "neutral",
        }
        for ext, label in expected.items():
            store.add_gold_task(class_id, ext, f"gold {ext}", label, "QA lead")
        store.assign_gold(class_id, [sara["id"], omar["id"]], "QA lead")
        answers = {
            sara["id"]: {
                "G1": "positive",
                "G2": "negative",
                "G3": "negative",
                "G4": "neutral",
            },
            omar["id"]: {
                "G1": "positive",
                "G2": "positive",
                "G3": "negative",
                "G4": "negative",
            },
        }
        for labeler_id, by_ext in answers.items():
            for assignment in store.assignments_for_labeler(labeler_id):
                ext = assignment["external_id"]
                if assignment["batch_id"] == class_id and ext in by_ext:
                    store.submit(assignment["id"], [{"label": by_ext[ext]}])

        sample = store.draw_review_sample(class_id, "2", "7", "95", "QA lead")
        detail = store.get_review_sample(sample["id"])
        assert detail is not None
        items = detail["items"]
        store.record_review_verdict(
            class_id, sample["id"], items[0]["item_id"], "correct", "QA lead", ""
        )
        store.record_review_verdict(
            class_id, sample["id"], items[1]["item_id"], "error", "QA lead", "wrong"
        )

        # 5. Wages.
        statement_id = store.create_wage_statement(
            "2026-12-21", "2026-12-27", "EGP", "2", created_by="QA lead"
        )
        store.add_wage_entry(
            statement_id, sara["id"], "37.5", "120.00", recorded_by="QA lead"
        )
        store.add_wage_entry(
            statement_id, omar["id"], "32.25", "95.50", recorded_by="QA lead"
        )
        return {
            "coco": coco_id,
            "span": span_id,
            "class": class_id,
            "sample": sample["id"],
            "statement": statement_id,
        }

    def check_five(self, store: Store, ids: dict[str, int]) -> None:
        boxes = store.box_agreement(ids["coco"], 0.3)
        self.assertEqual(boxes["matched"], 2)
        self.assertEqual(boxes["missing"], 1)
        self.assertEqual(boxes["extra"], 1)
        self.assertAlmostEqual(boxes["mean_iou"] or 0, 2 / 3)

        spans = store.quality(ids["span"])["original"]["span_agreement"]
        self.assertEqual(spans["tasks_compared"], 2)
        self.assertEqual(spans["pairs"][0]["exact"], 1)
        self.assertEqual(spans["pairs"][0]["partial_pairs"], 2)
        self.assertAlmostEqual(spans["pairs"][0]["partial_credit"], 16 / 21)
        self.assertAlmostEqual(spans["pairs"][0]["credited_rate"] or 0, 37 / 84)

        gold = {row["labeler_name"]: row for row in store.gold_scores(ids["class"])}
        self.assertEqual((gold["Sara"]["correct"], gold["Sara"]["answered"]), (3, 4))
        self.assertEqual((gold["Omar"]["correct"], gold["Omar"]["answered"]), (1, 4))
        self.assertEqual(len(store.list_gold(ids["class"])), 4)

        sample = store.get_review_sample(ids["sample"])
        assert sample is not None
        self.assertEqual((sample["reviewed"], sample["errors"]), (2, 1))
        self.assertAlmostEqual(sample["error_rate"] or 0, 0.5)
        self.assertAlmostEqual(sample["interval_low"] or 0, 0.0945, places=3)
        self.assertAlmostEqual(sample["interval_high"] or 0, 0.9055, places=3)
        self.assertEqual(
            sorted(item["verdict"] or "" for item in sample["items"]),
            ["correct", "error"],
        )

        statement = store.get_wage_statement(ids["statement"])
        assert statement is not None
        self.assertEqual(statement["currency"], "EGP")
        self.assertEqual(statement["total_hours"], "69.75")
        self.assertEqual(statement["total_pay"], "7579.88")
        pays = {e["labeler_name"]: e["pay"] for e in statement["entries"]}
        self.assertEqual(pays, {"Sara": "4500.00", "Omar": "3079.88"})

    def test_backup_restore_keeps_agreed_five(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            live_path = os.path.join(folder, "live.sqlite3")
            store = Store(live_path)
            try:
                ids = self.build(store)
                self.check_five(store, ids)
                backup_folder = os.path.join(folder, "backups")
                manifest = store.create_backup(backup_folder, created_by="QA lead")
                counts = manifest["counts"]
                self.assertEqual(counts["gold_tasks"], 4)
                self.assertEqual(counts["review_samples"], 1)
                self.assertEqual(counts["review_sample_items"], 2)
                self.assertEqual(counts["wage_statements"], 1)
                self.assertEqual(counts["wage_entries"], 2)
                verified = store.verify_backup(manifest["backup_path"])
                self.assertTrue(verified["ok"], verified["errors"])
                target = os.path.join(folder, "restored.sqlite3")
                restored = store.restore_backup(
                    manifest["backup_path"], target_path=target, actor="QA lead"
                )
                self.assertEqual(restored["counts"]["gold_tasks"], 4)
            finally:
                store.close()
            reopened = Store(target)
            try:
                self.check_five(reopened, ids)
            finally:
                reopened.close()

    def test_corrected_and_cancelled_states_survive_restore_over_target(
        self,
    ) -> None:
        """Hand-calc: Omar corrected 30h x 95.50 = 2865.00, Sara entry
        cancelled, so statement total 2865.00 / 30 hours. G4 withdrawn:
        Sara 2/3, Omar 1/3. Error verdict cleared: reviewed 1,
        errors 0, rate 0, Wilson 95% upper about 0.7935."""
        with tempfile.TemporaryDirectory() as folder:
            store = Store(os.path.join(folder, "live.sqlite3"))
            try:
                ids = self.build(store)
                statement = store.get_wage_statement(ids["statement"])
                assert statement is not None
                entries = {e["labeler_name"]: e for e in statement["entries"]}
                store.correct_wage_entry(
                    ids["statement"],
                    entries["Omar"]["id"],
                    "30",
                    "95.50",
                    reason="timesheet fix",
                    actor="QA lead",
                )
                store.cancel_wage_entry(
                    ids["statement"],
                    entries["Sara"]["id"],
                    reason="paid separately",
                    actor="QA lead",
                )
                gold = {
                    row["external_id"]: row for row in store.list_gold(ids["class"])
                }
                store.set_gold_status(
                    ids["class"],
                    gold["G4"]["item_id"],
                    "withdrawn",
                    "QA lead",
                    "key disputed",
                )
                sample = store.get_review_sample(ids["sample"])
                assert sample is not None
                error_item = next(
                    item for item in sample["items"] if item["verdict"] == "error"
                )
                store.clear_review_verdict(
                    ids["class"], ids["sample"], error_item["item_id"], "QA lead"
                )
                manifest = store.create_backup(
                    os.path.join(folder, "backups"), created_by="QA lead"
                )
                # One history row: the correction. The cancellation is
                # recorded on the entry itself plus an event.
                self.assertEqual(manifest["counts"]["wage_entry_history"], 1)
                target = os.path.join(folder, "restored.sqlite3")
                other = Store(target)
                other.add_labeler("Someone Else")
                other.close()
                store.restore_backup(
                    manifest["backup_path"],
                    target_path=target,
                    confirm_overwrite=True,
                    actor="QA lead",
                )
            finally:
                store.close()
            reopened = Store(target)
            try:
                statement = reopened.get_wage_statement(ids["statement"])
                assert statement is not None
                self.assertEqual(statement["total_hours"], "30")
                self.assertEqual(statement["total_pay"], "2865.00")
                history = reopened.wage_entry_history(entries["Omar"]["id"])
                self.assertGreaterEqual(len(history), 1)
                gold_scores = {
                    row["labeler_name"]: row
                    for row in reopened.gold_scores(ids["class"])
                }
                self.assertEqual(
                    (gold_scores["Sara"]["correct"], gold_scores["Sara"]["answered"]),
                    (2, 3),
                )
                self.assertEqual(
                    (gold_scores["Omar"]["correct"], gold_scores["Omar"]["answered"]),
                    (1, 3),
                )
                statuses = {
                    row["external_id"]: row["status"]
                    for row in reopened.list_gold(ids["class"])
                }
                self.assertEqual(statuses["G4"], "withdrawn")
                sample = reopened.get_review_sample(ids["sample"])
                assert sample is not None
                self.assertEqual((sample["reviewed"], sample["errors"]), (1, 0))
                self.assertAlmostEqual(sample["error_rate"] or 0, 0.0)
                self.assertAlmostEqual(sample["interval_high"] or 0, 0.7935, places=3)
                names = [row["name"] for row in reopened.list_labelers()]
                self.assertNotIn("Someone Else", names)
            finally:
                reopened.close()


if __name__ == "__main__":
    unittest.main()
