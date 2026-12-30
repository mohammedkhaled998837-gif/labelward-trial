"""Reversing an import clears the batch registers built on it.

Hand expectation first: one task imported from Label Studio, Sara
positive[0,5] against Omar negative[0,5], adjudicated positive.
On that one batch the lead then builds, in a normal week: a
training session for Omar (1 exercise, his negative against the
positive final), a review sample of size 1 from the population of
1 final, a review target corrected once and a review packet
corrected once (so their history holds 2 rows), and a span-review
queue entry for the differing spans. The file then turns out to
be the wrong export, so the lead reverses the import by typing
the batch name. Every register row above belongs to that batch
alone, so the reversal must clear all of them -- 1 training
exercise, 1 sample with its 1 item, 1 target, 1 packet, 2 history
rows, 1 span queue entry -- and finish with the batch gone, not
crash on a foreign key and leave the wrong file in place. The
training session itself is Omar's record, not the batch's, so it
stays, with no exercises left pointing at deleted tasks.
"""

import json
import unittest

from labelward.import_label_studio import parse_label_studio
from labelward.store import Store

LABELS = ["positive", "negative"]
REGISTERS = (
    "training_exercises",
    "review_samples",
    "review_sample_items",
    "review_sla_targets",
    "review_sla_entries",
    "review_sla_history",
    "span_review_items",
    "span_review_history",
)


def span_ann(name: str, label: str) -> dict[str, object]:
    return {
        "completed_by_name": name,
        "result": [
            {
                "type": "labels",
                "value": {"labels": [label], "start": 0, "end": 5, "text": "hello"},
            }
        ],
    }


class BatchDeleteRegistersTest(unittest.TestCase):
    def test_reverse_import_clears_batch_registers(self) -> None:
        store = Store(":memory:")
        tasks = [
            {
                "id": 1,
                "data": {"text": "hello world"},
                "annotations": [
                    span_ann("Sara", "positive"),
                    span_ann("Omar", "negative"),
                ],
            }
        ]
        result = parse_label_studio(json.dumps(tasks), LABELS)
        self.assertFalse(result["errors"], result["errors"])
        batch_id, _ = store.create_batch_from_import(
            "wrong-export", "classification", LABELS, "label_studio", result
        )
        assert isinstance(batch_id, int)
        item_id = store.list_items(batch_id)[0]["id"]
        store.adjudicate(
            item_id,
            [{"label": "positive", "bbox": None, "coord": None}],
            "the greeting is positive",
            "QA lead",
        )
        omar = next(r for r in store.list_labelers() if r["name"] == "Omar")
        store.create_training_session(
            omar["id"], "greetings", "pass bar", "80", "QA lead", batch_id=batch_id
        )
        store.draw_review_sample(batch_id, "1", "7", "95", "QA lead")
        target_id = store.add_review_sla_target(
            batch_id, "3", "client contract", "QA lead", "2026-12-01", "QA lead"
        )
        store.correct_review_sla_target(
            batch_id,
            target_id,
            "2",
            "client contract",
            "QA lead",
            "2026-12-01",
            "contract says two days",
            "QA lead",
        )
        entry_id = store.add_review_sla_entry(
            batch_id, "RV-1", "2026-12-02", "pending", "Lina", "QA lead"
        )
        store.correct_review_sla_entry(
            batch_id,
            entry_id,
            "RV-1",
            "2026-12-02",
            "reviewed",
            "Lina",
            "review finished",
            "QA lead",
            reviewed_date="2026-12-03",
        )
        store.add_span_review_item(
            batch_id, item_id, "Mona", "2026-12-02", "check span", "open", "QA lead"
        )
        counts = {
            table: store.db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in REGISTERS
        }
        self.assertEqual(
            counts,
            {
                "training_exercises": 1,
                "review_samples": 1,
                "review_sample_items": 1,
                "review_sla_targets": 1,
                "review_sla_entries": 1,
                "review_sla_history": 2,
                "span_review_items": 1,
                "span_review_history": 0,
            },
        )

        store.delete_batch(batch_id, "wrong-export")

        self.assertIsNone(store.get_batch(batch_id))
        for table in REGISTERS:
            left = store.db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            self.assertEqual(left, 0, table)
        sessions = store.db.execute(
            "SELECT COUNT(*) FROM training_sessions"
        ).fetchone()[0]
        self.assertEqual(sessions, 1)
        store.close()


if __name__ == "__main__":
    unittest.main()
