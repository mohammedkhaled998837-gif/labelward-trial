"""More undo/correct paths."""

import pathlib
import unittest

from labelward import exporters
from labelward.importers import parse_label_studio
from labelward.store import Store, StoreError

FIXTURES = pathlib.Path(__file__).resolve().parent.parent / "fixtures"
LABELS = ["positive", "negative", "neutral"]
NAMES = {"11": "سارة (Sara)", "12": "عمر (Omar)"}


class UndoMoreTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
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
        batch_id: int | None
        batch_id, _ = self.store.create_batch_from_import(
            "support-messages-december",
            "classification",
            LABELS,
            "label_studio",
            result,
            label_from_name="sentiment",
        )
        if batch_id is None:
            raise AssertionError("clean import created no batch")
        self.batch_id = batch_id
        self.items = {i["external_id"]: i for i in self.store.list_items(self.batch_id)}
        labelers = {entry["name"]: entry for entry in self.store.list_labelers()}
        self.sara = labelers["سارة (Sara)"]
        self.omar = labelers["عمر (Omar)"]

    def tearDown(self) -> None:
        self.store.close()

    def test_label_set_add_remove_rename(self) -> None:
        store = self.store
        store.add_label(self.batch_id, "spam", "QA lead")
        self.assertIn("spam", store.get_batch(self.batch_id)["label_set"])
        store.remove_label(self.batch_id, "spam", "QA lead")
        self.assertEqual(store.get_batch(self.batch_id)["label_set"], LABELS)
        with self.assertRaises(StoreError) as caught:
            store.remove_label(self.batch_id, "neutral", "QA lead")
        self.assertIn("used on", str(caught.exception))
        quality_before = store.quality(self.batch_id)
        store.rename_label(self.batch_id, "neutral", "mixed", "QA lead")
        quality_after = store.quality(self.batch_id)
        self.assertEqual(quality_before["raw_agreed"], quality_after["raw_agreed"])
        self.assertAlmostEqual(
            quality_before["pairwise"][0]["kappa"],
            quality_after["pairwise"][0]["kappa"],
        )
        store.rename_label(self.batch_id, "mixed", "neutral", "QA lead")
        self.assertEqual(store.get_batch(self.batch_id)["label_set"], LABELS)
        events = store.list_events(self.batch_id)
        self.assertTrue(any(e["kind"] == "label_renamed" for e in events))

    def test_swap_names_and_back_counts_unchanged(self) -> None:
        store = self.store
        store.swap_labeler_names(self.sara["id"], self.omar["id"], "QA lead")
        self.assertEqual(store.get_labeler(self.sara["id"])["name"], "عمر (Omar)")
        store.swap_labeler_names(self.sara["id"], self.omar["id"], "QA lead")
        self.assertEqual(store.get_labeler(self.sara["id"])["name"], "سارة (Sara)")
        quality = store.quality(self.batch_id)
        profiles = {p["name"]: p for p in quality["per_labeler"]}
        self.assertEqual(profiles["سارة (Sara)"]["submitted"], 11)
        self.assertEqual(profiles["سارة (Sara)"]["cancelled"], 1)

    def test_remove_labeler_with_work_refused_without_work_ok(self) -> None:
        with self.assertRaises(StoreError):
            self.store.remove_labeler(self.sara["id"])
        extra, _ = self.store.add_labeler("Extra")
        self.assertTrue(self.store.remove_labeler(extra["id"]))
        self.assertFalse(self.store.remove_labeler(extra["id"]))

    def test_merge_and_undo_merge(self) -> None:
        store = self.store
        extra, _ = store.add_labeler("Sara (second record)")
        # Give the extra record one task of its own in a second batch is
        # complex; merging an empty record still exercises the path.
        merge_id = store.merge_labelers(self.sara["id"], extra["id"], "QA lead")
        self.assertTrue(store.undo_merge_labelers(merge_id, "QA lead"))
        self.assertFalse(store.undo_merge_labelers(merge_id, "QA lead"))

    def test_withdraw_label_and_resubmit(self) -> None:
        store = self.store
        omar_assignments = {
            a["external_id"]: a for a in store.assignments_for_labeler(self.omar["id"])
        }
        assignment = omar_assignments["5"]
        self.assertTrue(store.withdraw_label(assignment["id"], "عمر (Omar)"))
        self.assertFalse(store.withdraw_label(assignment["id"], "عمر (Omar)"))
        quality = store.quality(self.batch_id)
        # Current agreement loses the withdrawn pair; original keeps it.
        self.assertEqual(quality["raw_compared"], 9)
        self.assertEqual(quality["original"]["raw_compared"], 10)
        store.submit(
            assignment["id"], [{"label": "negative", "bbox": None, "coord": None}]
        )
        quality = store.quality(self.batch_id)
        self.assertEqual(quality["raw_compared"], 10)
        self.assertEqual(quality["raw_agreed"], 7)

    def test_cancelled_assignment_uncancelled_by_submitting(self) -> None:
        store = self.store
        sara_assignments = {
            a["external_id"]: a for a in store.assignments_for_labeler(self.sara["id"])
        }
        cancelled = sara_assignments["12"]
        self.assertEqual(cancelled["status"], "cancelled")
        store.submit(
            cancelled["id"], [{"label": "negative", "bbox": None, "coord": None}]
        )
        detail = store.get_assignment(cancelled["id"])
        self.assertEqual(detail["status"], "submitted")
        # The cancelled record remains in history.
        state = store.item_state(self.items["12"]["id"])
        self.assertEqual(len(state["cancelled"]), 1)

    def test_reassign_pending_and_exclude_unexclude(self) -> None:
        store = self.store
        # Task 11 is Sara-only; add Omar, then reassign his pending slot
        # to a third labeler, then remove it: back to 10 double-labeled.
        third, _ = store.add_labeler("ليلى")
        store.assign_batch(self.batch_id, [self.sara["id"], self.omar["id"]], 11)
        omar_pending = [
            a
            for a in store.assignments_for_labeler(self.omar["id"])
            if a["status"] == "pending"
        ]
        self.assertEqual(len(omar_pending), 1)
        store.reassign_assignment(omar_pending[0]["id"], third["id"], "QA lead")
        store.remove_assignment(omar_pending[0]["id"])
        quality = store.quality(self.batch_id)
        self.assertEqual(quality["double_finished"], 10)
        # Exclude task 12: delivery of the rest is not blocked by it once
        # everything else is final; un-exclude restores it.
        store.exclude_item(self.items["12"]["id"], "Test exclusion", "QA lead")
        state = store.item_state(self.items["12"]["id"])
        self.assertIsNotNone(state["exclusion"])
        self.assertTrue(store.unexclude_item(self.items["12"]["id"], "QA lead"))
        self.assertFalse(store.unexclude_item(self.items["12"]["id"], "QA lead"))

    def test_edit_rework_note_and_idempotent_undos(self) -> None:
        store = self.store
        omar_assignments = {
            a["external_id"]: a for a in store.assignments_for_labeler(self.omar["id"])
        }
        store.request_rework(omar_assignments["5"]["id"], "First note.", "QA lead")
        store.edit_rework_note(omar_assignments["5"]["id"], "Clearer note.", "QA lead")
        detail = store.get_assignment(omar_assignments["5"]["id"])
        self.assertEqual(detail["open_rework"]["reason"], "Clearer note.")
        events = store.list_events(self.batch_id)
        self.assertTrue(any("First note." in (e["detail"] or "") for e in events))
        self.assertTrue(store.recall_rework(omar_assignments["5"]["id"]))
        self.assertFalse(store.recall_rework(omar_assignments["5"]["id"]))
        # Undo adjudication twice: second is recognised, not an error.
        store.adjudicate(
            self.items["5"]["id"],
            [{"label": "negative", "bbox": None, "coord": None}],
            "A complaint.",
            "QA lead",
        )
        self.assertTrue(store.undo_adjudication(self.items["5"]["id"], "QA"))
        self.assertFalse(store.undo_adjudication(self.items["5"]["id"], "QA"))

    def test_excluded_task_listed_in_report_and_counts_reconcile(self) -> None:
        store = self.store
        for external_id, label in (
            ("5", "negative"),
            ("6", "negative"),
            ("7", "positive"),
            ("8", "negative"),
        ):
            store.adjudicate(
                self.items[external_id]["id"],
                [{"label": label, "bbox": None, "coord": None}],
                "Reason.",
                "QA lead",
            )
        store.accept_all_singles(self.batch_id, "QA lead", "Tail accepted.")
        store.exclude_item(self.items["12"]["id"], "Held back", "QA lead")
        delivery = exporters.make_delivery(
            store, self.batch_id, "report", created_by="QA lead"
        )
        report = delivery["content"].decode("utf-8")
        self.assertIn("Tasks imported: 12", report)
        self.assertIn("Tasks delivered: 11", report)
        self.assertIn("Tasks excluded: 1", report)
        self.assertIn("12: excluded: Held back", report)


if __name__ == "__main__":
    unittest.main()
