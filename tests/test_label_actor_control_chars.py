"""Who changes labels or undoes assignment work is read as typed.

The label name itself was already guarded, but the actor typed beside
adding, removing, or renaming a label went into the event history
untouched, as did who withdraws a label, reassigns work, edits a
rework note, or un-excludes a task: a VT/FF/NEL at either end was
stored invisibly, an internal control character likewise, and a
poisoned actor on an already-done door was silently ignored. Every
one of these doors refuses the raw actor, naming the field and the
U+XXXX code, and changes nothing. Tab stays allowed and Arabic
actors pass whole.
"""

import pathlib
import unittest

from labelward.importers import parse_label_studio
from labelward.store import Store, StoreError
from labelward.store_batches_assign import LabelerQueueRow

FIXTURES = pathlib.Path(__file__).resolve().parent.parent / "fixtures"
LABELS = ["positive", "negative", "neutral"]
NAMES = {"11": "سارة (Sara)", "12": "عمر (Omar)"}
POISONED = [
    ("lead\x0b", "U+000B"),
    ("\x0clead", "U+000C"),
    ("lead\x85", "U+0085"),
    ("le\x01ad", "U+0001"),
    ("lead\n", "U+000A"),
]


class LabelActorControlCharsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)
        content = (FIXTURES / "clean/label-studio-export.json").read_text(
            encoding="utf-8"
        )
        result = parse_label_studio(
            content,
            LABELS,
            annotator_map=NAMES,
            label_from_name="sentiment",
            date_field="received_date",
        )
        batch_id, _ = self.store.create_batch_from_import(
            "actor-control-chars",
            "classification",
            LABELS,
            "label_studio",
            result,
            label_from_name="sentiment",
        )
        if batch_id is None:
            raise AssertionError("clean import created no batch")
        self.batch_id = batch_id
        self.items = {i["external_id"]: i for i in self.store.list_items(batch_id)}
        labelers = {entry["name"]: entry for entry in self.store.list_labelers()}
        self.sara = labelers["سارة (Sara)"]
        self.omar = labelers["عمر (Omar)"]

    def label_set(self) -> list[str]:
        batch = self.store.get_batch(self.batch_id)
        if batch is None:
            raise AssertionError("batch vanished")
        return list(batch["label_set"])

    def omar_assignment(self, external_id: str) -> LabelerQueueRow:
        for assignment in self.store.assignments_for_labeler(self.omar["id"]):
            if assignment["external_id"] == external_id:
                return assignment
        raise AssertionError(f"no Omar assignment for task {external_id}")

    def test_label_set_actors_refused_and_nothing_changes(self) -> None:
        for actor, code in POISONED:
            with self.subTest(code=code):
                with self.assertRaises(StoreError) as ctx:
                    self.store.add_label(self.batch_id, "spam", actor)
                self.assertIn("who changes the label set", str(ctx.exception))
                self.assertIn(code, str(ctx.exception))
                self.assertEqual(self.label_set(), LABELS)
        # A poisoned actor is refused even when the label is absent,
        # not silently answered with False.
        with self.assertRaises(StoreError) as ctx:
            self.store.remove_label(self.batch_id, "spam", "lead\x0b")
        self.assertIn("U+000B", str(ctx.exception))
        # Clean Arabic actor with a tab is stored whole in the event.
        self.store.add_label(self.batch_id, "spam", "سارة\tالقائدة")
        self.assertEqual(self.label_set(), LABELS + ["spam"])
        events = self.store.list_events(self.batch_id)
        added = [e for e in events if e["kind"] == "label_added"]
        self.assertEqual(added[0]["actor"], "سارة\tالقائدة")
        with self.assertRaises(StoreError):
            self.store.remove_label(self.batch_id, "spam", "\x85lead")
        self.assertEqual(self.label_set(), LABELS + ["spam"])
        with self.assertRaises(StoreError):
            self.store.rename_label(self.batch_id, "spam", "junk", "lead\x0c")
        self.assertEqual(self.label_set(), LABELS + ["spam"])
        self.store.rename_label(self.batch_id, "spam", "junk", "سارة")
        self.assertEqual(self.label_set(), LABELS + ["junk"])
        self.assertTrue(self.store.remove_label(self.batch_id, "junk", "سارة"))
        self.assertEqual(self.label_set(), LABELS)

    def test_assignment_undo_actors_refused_and_nothing_changes(self) -> None:
        store = self.store
        assignment5 = self.omar_assignment("5")
        for actor, code in POISONED:
            with self.subTest(code=code):
                with self.assertRaises(StoreError) as ctx:
                    store.withdraw_label(assignment5["id"], actor)
                self.assertIn("who withdraws this label", str(ctx.exception))
                self.assertIn(code, str(ctx.exception))
        detail = store.get_assignment(assignment5["id"])
        self.assertEqual(detail["status"], "submitted")
        self.assertTrue(store.withdraw_label(assignment5["id"], "عمر\tالمصنّف"))
        # Already withdrawn: a poisoned actor is still refused by name.
        with self.assertRaises(StoreError) as ctx:
            store.withdraw_label(assignment5["id"], "lead\x0b")
        self.assertIn("U+000B", str(ctx.exception))

        third, _ = store.add_labeler("ليلى")
        store.assign_batch(self.batch_id, [self.sara["id"], self.omar["id"]], 11)
        # Task 5 is also pending again after the withdrawal above;
        # the reassignment door is exercised on task 11's slot.
        pending = [
            a
            for a in store.assignments_for_labeler(self.omar["id"])
            if a["status"] == "pending" and a["external_id"] == "11"
        ]
        self.assertEqual(len(pending), 1)
        with self.assertRaises(StoreError) as ctx:
            store.reassign_assignment(pending[0]["id"], third["id"], "lead\x85")
        self.assertIn("who reassigns this work", str(ctx.exception))
        self.assertIn("U+0085", str(ctx.exception))
        still = [
            a
            for a in store.assignments_for_labeler(self.omar["id"])
            if a["status"] == "pending" and a["external_id"] == "11"
        ]
        self.assertEqual(len(still), 1)
        store.reassign_assignment(pending[0]["id"], third["id"], "سارة")
        self.assertEqual(
            [
                a
                for a in store.assignments_for_labeler(self.omar["id"])
                if a["status"] == "pending" and a["external_id"] == "11"
            ],
            [],
        )

        assignment6 = self.omar_assignment("6")
        store.request_rework(assignment6["id"], "First note.", "سارة")
        with self.assertRaises(StoreError) as ctx:
            store.edit_rework_note(assignment6["id"], "Clearer note.", "lead\x01")
        self.assertIn("who edits the rework note", str(ctx.exception))
        self.assertIn("U+0001", str(ctx.exception))
        detail6 = store.get_assignment(assignment6["id"])
        self.assertEqual(detail6["open_rework"]["reason"], "First note.")
        store.edit_rework_note(assignment6["id"], "Clearer note.", "سارة")
        detail6 = store.get_assignment(assignment6["id"])
        self.assertEqual(detail6["open_rework"]["reason"], "Clearer note.")

        store.exclude_item(self.items["12"]["id"], "Test exclusion", "سارة")
        with self.assertRaises(StoreError) as ctx:
            store.unexclude_item(self.items["12"]["id"], "lead\x0c")
        self.assertIn("who un-excludes this task", str(ctx.exception))
        self.assertIn("U+000C", str(ctx.exception))
        self.assertIsNotNone(store.item_state(self.items["12"]["id"])["exclusion"])
        self.assertTrue(store.unexclude_item(self.items["12"]["id"], "سارة"))
        self.assertIsNone(store.item_state(self.items["12"]["id"])["exclusion"])
        # Not excluded any more: a poisoned actor is still refused.
        with self.assertRaises(StoreError) as ctx:
            store.unexclude_item(self.items["12"]["id"], "lead\x0b")
        self.assertIn("U+000B", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
