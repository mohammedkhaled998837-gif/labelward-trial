"""Quality-bar, rename, undo and recall actors are read as typed.

Who sets or clears the quality bar, who renames the batch, who
undoes an adjudication, and who recalls a send-back used to pass
with no control-character guard: VT/FF/NEL around the bar setter
vanished in the strip and the clean spelling was stored silently,
an internal control character was stored invisibly in
quality_bar_set_by and the event history, and a poisoned undo or
recall on an already-done door was silently ignored as already
done. Each door refuses the raw value, naming the field and the
U+XXXX code, and changes nothing. Tab stays allowed and Arabic
passes whole.
"""

import pathlib
import unittest

from labelward.importers import parse_label_studio
from labelward.store import Store, StoreError

FIXTURES = pathlib.Path(__file__).resolve().parent.parent / "fixtures"
LABELS = ["positive", "negative", "neutral"]
NAMES = {"11": "سارة (Sara)", "12": "عمر (Omar)"}
POISONED = [
    ("Lead\x0b", "U+000B"),
    ("\x0cLead", "U+000C"),
    ("Lead\x85", "U+0085"),
    ("Le\x01ad", "U+0001"),
    ("Lead\n", "U+000A"),
]


class QualityBarActorControlCharsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)
        content = (FIXTURES / "clean/label-studio-export.json").read_text(
            encoding="utf-8"
        )
        result = parse_label_studio(
            content, LABELS, annotator_map=NAMES, date_field="received_date"
        )
        batch_id, _ = self.store.create_batch_from_import(
            "bar-actor-control-chars", "classification", LABELS, "label_studio", result
        )
        if batch_id is None:
            raise AssertionError("clean import created no batch")
        self.batch_id = batch_id
        labelers = {entry["name"]: entry for entry in self.store.list_labelers()}
        assignments = {
            a["external_id"]: a
            for a in self.store.assignments_for_labeler(labelers["عمر (Omar)"]["id"])
        }
        self.assignment = assignments["5"]
        items = {i["external_id"]: i for i in self.store.list_items(batch_id)}
        self.item = items["5"]

    def bar(self) -> tuple[object, object]:
        batch = self.store.get_batch(self.batch_id)
        if batch is None:
            raise AssertionError("batch vanished")
        return batch["quality_bar_percent"], batch["quality_bar_set_by"]

    def adjudication_count(self) -> int:
        row = self.store.db.execute(
            "SELECT COUNT(*) AS n FROM adjudications WHERE item_id = ?",
            (self.item["id"],),
        ).fetchone()
        return int(row["n"])

    def test_bar_set_and_clear_actors_refused(self) -> None:
        for actor, code in POISONED:
            with self.subTest(door="set", code=code):
                with self.assertRaises(StoreError) as ctx:
                    self.store.set_quality_bar(self.batch_id, 80, actor)
                self.assertIn("who sets the quality bar", str(ctx.exception))
                self.assertIn(code, str(ctx.exception))
                self.assertEqual(self.bar(), (None, None))
        self.store.set_quality_bar(self.batch_id, 80, "ليلى\tQA")
        self.assertEqual(self.bar(), (80.0, "ليلى\tQA"))
        for actor, code in POISONED:
            with self.subTest(door="clear", code=code):
                with self.assertRaises(StoreError) as ctx:
                    self.store.clear_quality_bar(self.batch_id, actor)
                self.assertIn("who clears the quality bar", str(ctx.exception))
                self.assertIn(code, str(ctx.exception))
                self.assertEqual(self.bar(), (80.0, "ليلى\tQA"))
        self.store.clear_quality_bar(self.batch_id, "ليلى\tQA")
        self.assertEqual(self.bar(), (None, None))

    def test_rename_actor_refused(self) -> None:
        for actor, code in POISONED:
            with self.subTest(code=code):
                with self.assertRaises(StoreError) as ctx:
                    self.store.rename_batch(self.batch_id, "renamed-batch", actor)
                self.assertIn("who renames the batch", str(ctx.exception))
                self.assertIn(code, str(ctx.exception))
                batch = self.store.get_batch(self.batch_id)
                self.assertEqual(
                    batch["name"] if batch else None, "bar-actor-control-chars"
                )
        self.store.rename_batch(self.batch_id, "دفعة يناير", "ليلى\tQA")
        events = self.store.list_events(self.batch_id)
        renamed = [e for e in events if e["kind"] == "batch_renamed"]
        self.assertEqual(len(renamed), 1)
        self.assertEqual(renamed[0]["actor"], "ليلى\tQA")

    def test_undo_adjudication_and_recall_actors_refused(self) -> None:
        self.store.adjudicate(
            self.item["id"],
            [{"label": "negative", "bbox": None, "coord": None}],
            "A complaint.",
            "QA lead",
        )
        for actor, code in POISONED:
            with self.subTest(door="undo", code=code):
                with self.assertRaises(StoreError) as ctx:
                    self.store.undo_adjudication(self.item["id"], actor)
                self.assertIn("who undoes this adjudication", str(ctx.exception))
                self.assertIn(code, str(ctx.exception))
                self.assertEqual(self.adjudication_count(), 1)
        self.assertTrue(self.store.undo_adjudication(self.item["id"], "ليلى\tQA"))
        self.assertEqual(self.adjudication_count(), 0)
        with self.assertRaises(StoreError) as ctx:
            self.store.undo_adjudication(self.item["id"], "Lead\x0c")
        self.assertIn("U+000C", str(ctx.exception))
        self.assertFalse(self.store.undo_adjudication(self.item["id"], "QA lead"))

        self.store.request_rework(self.assignment["id"], "Fix it.", "QA lead")
        for actor, code in POISONED:
            with self.subTest(door="recall", code=code):
                with self.assertRaises(StoreError) as ctx:
                    self.store.recall_rework(self.assignment["id"], actor)
                self.assertIn("who recalls this send-back", str(ctx.exception))
                self.assertIn(code, str(ctx.exception))
                detail = self.store.get_assignment(self.assignment["id"])
                self.assertEqual(detail["status"] if detail else None, "rework")
        self.assertTrue(self.store.recall_rework(self.assignment["id"], "ليلى\tQA"))
        with self.assertRaises(StoreError) as ctx:
            self.store.recall_rework(self.assignment["id"], "Lead\x85")
        self.assertIn("U+0085", str(ctx.exception))
        self.assertFalse(self.store.recall_rework(self.assignment["id"], "QA lead"))


if __name__ == "__main__":
    unittest.main()
