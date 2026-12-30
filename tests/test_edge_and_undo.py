"""Edge fixtures (fixtures/edge/README.md) and undo/correct paths.

Every screen action has a way back: import reversed, assignment changed,
label corrected, adjudication changed/undone with the original preserved,
send-back recalled, single-label acceptance undone, quality bar cleared,
names corrected, delivery superseded by a corrected delivery.
"""

import hashlib
import pathlib
import unittest

from labelward import exporters
from labelward.import_common import ImportResult
from labelward.importers import parse_csv, parse_label_studio
from labelward.store import Store, StoreError

FIXTURES = pathlib.Path(__file__).resolve().parent.parent / "fixtures"
LABELS = ["positive", "negative", "neutral"]
NAMES = {"11": "سارة (Sara)", "12": "عمر (Omar)"}


def import_edge(
    store: Store, filename: str, batch_name: str
) -> tuple[int, ImportResult]:
    content = (FIXTURES / "edge" / filename).read_text(encoding="utf-8")
    result = parse_label_studio(
        content,
        LABELS,
        annotator_map=NAMES,
        label_from_name="sentiment",
        date_field="received_date",
    )
    batch_id, _ = store.create_batch_from_import(
        batch_name,
        "classification",
        LABELS,
        "label_studio",
        result,
        content_hash=hashlib.sha256(content.encode()).hexdigest(),
    )
    if batch_id is None:
        raise AssertionError(f"import of {filename} created no batch")
    return batch_id, result


class EdgeFixturesTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")

    def tearDown(self) -> None:
        self.store.close()

    def test_all_agree_single_label_kappa_and_alpha_undefined(self) -> None:
        batch_id, result = import_edge(
            self.store, "all-agree-single-label.json", "all agree"
        )
        self.assertEqual(result["errors"], [])
        quality = self.store.quality(batch_id)
        self.assertEqual((quality["raw_agreed"], quality["raw_compared"]), (4, 4))
        self.assertIsNone(quality["pairwise"][0]["kappa"])
        self.assertIsNone(quality["alpha"])
        self.assertEqual(quality["disagreements"], [])
        self.assertEqual(quality["final_counts"], {"agreed": 4})
        for profile in quality["per_labeler"]:
            self.assertEqual(
                (profile["matched_final"], profile["compared_with_final"]),
                (4, 4),
            )

    def test_single_labeler_agreement_not_measurable(self) -> None:
        batch_id, _ = import_edge(self.store, "single-labeler.json", "single labeler")
        quality = self.store.quality(batch_id)
        self.assertEqual(quality["raw_compared"], 0)
        self.assertIsNone(quality["raw_agreement"])
        self.assertEqual(quality["pairwise"], [])
        self.assertIsNone(quality["alpha"])
        self.assertEqual(quality["final_total"], 0)
        accepted = self.store.accept_all_singles(
            batch_id, "QA lead", "Only one labeler on this batch."
        )
        self.assertEqual(len(accepted), 4)
        quality = self.store.quality(batch_id)
        self.assertEqual(quality["final_counts"], {"single-labeled": 4})
        self.assertEqual(
            quality["per_label_final"], {"positive": 2, "negative": 1, "neutral": 1}
        )

    def test_label_outside_set_rejected_not_added(self) -> None:
        batch_id, result = import_edge(
            self.store, "label-outside-set.json", "outside set"
        )
        self.assertEqual(result["records_read"], 4)
        self.assertEqual(len(result["items"]), 2)
        self.assertEqual(result["records_rejected"], 2)
        joined = "\n".join(result["errors"])
        self.assertIn("record 2", joined)
        self.assertIn("'angry'", joined)
        self.assertIn("record 4", joined)
        self.assertIn("'urgent'", joined)
        self.assertEqual(self.store.get_batch(batch_id)["label_set"], LABELS)

    def test_unannotated_batch_assigns_and_labels(self) -> None:
        batch_id, result = import_edge(
            self.store, "unannotated-batch.json", "unannotated"
        )
        self.assertEqual(len(result["items"]), 3)
        quality = self.store.quality(batch_id)
        self.assertEqual(quality["raw_compared"], 0)
        self.assertEqual(quality["no_final_counts"], {"no labels yet": 3})
        sara, _ = self.store.add_labeler("سارة (Sara)")
        omar, _ = self.store.add_labeler("عمر (Omar)")
        outcome = self.store.assign_batch(batch_id, [sara["id"], omar["id"]], 1)
        self.assertEqual(outcome["created"], 4)  # 3 primary + 1 overlap
        for assignment in self.store.assignments_for_labeler(sara["id"]):
            if assignment["status"] == "pending":
                self.store.submit(
                    assignment["id"],
                    [{"label": "positive", "bbox": None, "coord": None}],
                )
        for assignment in self.store.assignments_for_labeler(omar["id"]):
            if assignment["status"] == "pending":
                self.store.submit(
                    assignment["id"],
                    [{"label": "positive", "bbox": None, "coord": None}],
                )
        quality = self.store.quality(batch_id)
        self.assertEqual(quality["double_finished"], 1)
        self.assertEqual(quality["final_counts"].get("agreed"), 1)


class UndoCorrectTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        content = (FIXTURES / "clean/tasks.csv").read_text(encoding="utf-8")
        self.content_hash = hashlib.sha256(content.encode()).hexdigest()
        result = parse_csv(
            content,
            LABELS,
            columns={
                "id": "task_id",
                "text": "text",
                "image": "image",
                "label": "existing_label",
                "annotator": "labeler_id",
                "date": "received_date",
            },
            annotator_map={"11": "سارة", "12": "عمر"},
        )
        self.result = result
        batch_id, _ = self.store.create_batch_from_import(
            "CSV batch",
            "classification",
            LABELS,
            "csv",
            result,
            content_hash=self.content_hash,
        )
        if batch_id is None:
            raise AssertionError("CSV import created no batch")
        self.batch_id = batch_id
        self.sara, _ = self.store.add_labeler("سارة")
        self.omar, _ = self.store.add_labeler("عمر")

    def tearDown(self) -> None:
        self.store.close()

    def test_import_reversed_then_same_file_can_be_reimported(self) -> None:
        with self.assertRaises(StoreError):
            self.store.delete_batch(self.batch_id, "wrong name")
        self.store.delete_batch(self.batch_id, "CSV batch")
        self.assertEqual(self.store.list_batches(), [])
        batch_id, _ = self.store.create_batch_from_import(
            "CSV batch",
            "classification",
            LABELS,
            "csv",
            self.result,
            content_hash=self.content_hash,
        )
        self.assertIsNotNone(batch_id)

    def test_names_corrected(self) -> None:
        self.store.rename_batch(self.batch_id, "December CSV")
        self.assertEqual(self.store.get_batch(self.batch_id)["name"], "December CSV")
        self.store.rename_labeler(self.sara["id"], "سارة (Sara)")
        self.assertEqual(self.store.get_labeler(self.sara["id"])["name"], "سارة (Sara)")
        with self.assertRaises(StoreError):
            self.store.rename_labeler(self.omar["id"], "سارة (Sara)")

    def test_assignment_changed_and_label_corrected(self) -> None:
        self.store.assign_batch(self.batch_id, [self.sara["id"], self.omar["id"]], 0)
        pending = [
            a
            for a in self.store.assignments_for_labeler(self.sara["id"])
            if a["status"] == "pending"
        ]
        self.store.remove_assignment(pending[0]["id"])
        self.assertIsNone(self.store.get_assignment(pending[0]["id"]))
        # Label correction keeps the previous answer in history.
        target = pending[1]
        self.store.submit(
            target["id"], [{"label": "neutral", "bbox": None, "coord": None}]
        )
        self.store.submit(
            target["id"], [{"label": "negative", "bbox": None, "coord": None}]
        )
        detail = self.store.get_assignment(target["id"])
        self.assertEqual(detail["submission"]["label"], "negative")
        self.assertEqual(detail["submission"]["original_label"], "neutral")
        with self.assertRaises(StoreError):
            self.store.remove_assignment(target["id"])  # submitted, not pending

    def test_adjudication_changed_and_undone_original_preserved(self) -> None:
        items = self.store.list_items(self.batch_id)
        item = items[1]
        self.store.adjudicate(
            item["id"],
            [{"label": "negative", "bbox": None, "coord": None}],
            "First reading: a complaint.",
            "QA lead",
        )
        self.store.adjudicate(
            item["id"],
            [{"label": "neutral", "bbox": None, "coord": None}],
            "On re-reading it is a status question, not a complaint.",
            "QA lead",
        )
        state = self.store.item_state(item["id"])
        self.assertEqual(state["final"]["label"], "neutral")
        events = self.store.list_events(self.batch_id)
        self.assertTrue(
            any(
                "changed from 'negative'" in (e["detail"] or "")
                and "First reading" in (e["detail"] or "")
                for e in events
            )
        )
        self.store.undo_adjudication(item["id"], "QA lead")
        self.assertIsNone(self.store.item_state(item["id"])["adjudication"])

    def test_send_back_recalled_and_acceptance_undone(self) -> None:
        self.store.assign_batch(self.batch_id, [self.sara["id"], self.omar["id"]], 0)
        submitted = [
            a
            for a in self.store.assignments_for_labeler(self.sara["id"])
            if a["status"] == "submitted"
        ][0]
        self.store.request_rework(submitted["id"], "Check again.", "QA lead")
        self.store.recall_rework(submitted["id"], "QA lead")
        detail = self.store.get_assignment(submitted["id"])
        self.assertEqual(detail["status"], "submitted")
        self.assertEqual(detail["submission"]["status"], "active")
        accepted = self.store.accept_all_singles(
            self.batch_id, "QA lead", "Tail accepted."
        )
        self.assertTrue(accepted)
        item = next(
            i
            for i in self.store.list_items(self.batch_id)
            if i["external_id"] == accepted[0]
        )
        self.store.undo_accept_single(item["id"], "QA lead")
        self.assertIsNone(self.store.item_state(item["id"])["accepted_single"])

    def test_quality_bar_cleared(self) -> None:
        self.store.set_quality_bar(self.batch_id, 80, "QA lead")
        self.store.clear_quality_bar(self.batch_id, "QA lead")
        self.assertIsNone(self.store.get_batch(self.batch_id)["quality_bar_percent"])
        with self.assertRaises(StoreError):
            self.store.send_back_below_bar(self.batch_id, "fix", "QA lead")

    def test_delivery_superseded_by_corrected_delivery(self) -> None:
        self.store.assign_batch(self.batch_id, [self.sara["id"], self.omar["id"]], 0)
        for labeler in (self.sara, self.omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                if assignment["status"] == "pending":
                    self.store.submit(
                        assignment["id"],
                        [{"label": "positive", "bbox": None, "coord": None}],
                    )
        self.store.accept_all_singles(
            self.batch_id, "QA lead", "Single-labeled batch accepted."
        )
        first = exporters.make_delivery(
            self.store, self.batch_id, "csv", created_by="QA lead"
        )
        # Correct one final in the open (resubmitting after
        # delivery is refused; Correct delivered final is the path):
        # the corrected delivery supersedes, old kept.
        assignment = [
            a
            for a in self.store.assignments_for_labeler(self.sara["id"])
            if a["status"] == "submitted"
        ][0]
        with self.assertRaises(StoreError):
            self.store.submit(
                assignment["id"],
                [{"label": "negative", "bbox": None, "coord": None}],
            )
        exporters.correct_final(
            self.store,
            assignment["item_id"],
            [{"label": "negative", "bbox": None, "coord": None}],
            "Customer confirmed the refund never landed.",
            "First reading took the promise for the refund.",
            "QA lead",
        )
        second = [
            d
            for d in self.store.list_deliveries(self.batch_id)
            if d["format"] == "csv" and d["version_no"] == 2
        ][0]
        self.assertEqual(second["supersedes_id"], first["id"])
        self.assertNotEqual(first["sha256"], second["sha256"])
        self.assertIsNotNone(self.store.get_delivery(first["id"]))

    def test_coco_delivery_refused_for_classification(self) -> None:
        with self.assertRaises(StoreError) as caught:
            exporters.make_delivery(
                self.store,
                self.batch_id,
                "coco",
                exclude_unfinished=True,
                created_by="QA lead",
            )
        self.assertIn("no image boxes", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
