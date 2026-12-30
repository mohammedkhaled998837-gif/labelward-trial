import pathlib
import unittest

from labelward.importers import parse_coco, parse_label_studio
from labelward.store import Store, StoreError

FIXTURES = pathlib.Path(__file__).resolve().parent.parent / "fixtures"
LABELS = ["positive", "negative", "neutral"]
NAMES = {"11": "Sara", "12": "Omar"}

ADJUDICATIONS = {
    "5": ("negative", "A week with no reply is a complaint, not a neutral statement."),
    "6": ("negative", "Double charge with no refund is a complaint."),
    "7": ("positive", "Explicit thanks and praise for the employee."),
    "8": ("negative", "A broken export button is a defect report, i.e. negative."),
}


def import_clean(store: Store) -> tuple[int, int]:
    content = (FIXTURES / "clean/label-studio-export.json").read_text(encoding="utf-8")
    result = parse_label_studio(
        content, LABELS, annotator_map=NAMES, date_field="received_date"
    )
    batch_id, report_id = store.create_batch_from_import(
        "Support messages", "classification", LABELS, "label_studio", result
    )
    if batch_id is None:
        raise AssertionError("clean import created no batch")
    return batch_id, report_id


class HandCalculationTest(unittest.TestCase):
    """Expected agreement numbers must match exactly."""

    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.batch_id, _ = import_clean(self.store)

    def tearDown(self) -> None:
        self.store.close()

    def test_agreement_numbers(self) -> None:
        quality = self.store.quality(self.batch_id)
        self.assertEqual(quality["items_total"], 12)
        self.assertEqual(quality["double_finished"], 10)
        self.assertEqual(quality["raw_agreed"], 6)
        self.assertEqual(quality["raw_compared"], 10)
        self.assertAlmostEqual(quality["raw_agreement"], 3 / 5, places=9)
        self.assertEqual(len(quality["pairwise"]), 1)
        pair = quality["pairwise"][0]
        self.assertAlmostEqual(pair["kappa"], 7 / 17, places=9)
        self.assertAlmostEqual(quality["alpha"], 3 / 7, places=9)
        disagreement_ids = [s["item"]["external_id"] for s in quality["disagreements"]]
        self.assertEqual(disagreement_ids, ["5", "6", "7", "8"])

    def test_adjudication_and_error_profiles(self) -> None:
        items = {i["external_id"]: i for i in self.store.list_items(self.batch_id)}
        for external_id, (label, reason) in ADJUDICATIONS.items():
            self.store.adjudicate(
                items[external_id]["id"],
                [{"label": label, "bbox": None, "coord": None}],
                reason,
                "Layla",
            )
        quality = self.store.quality(self.batch_id)
        profiles = {p["name"]: p for p in quality["per_labeler"]}
        sara, omar = profiles["Sara"], profiles["Omar"]
        self.assertEqual((sara["matched_final"], sara["compared_with_final"]), (9, 10))
        self.assertEqual((omar["matched_final"], omar["compared_with_final"]), (7, 10))
        self.assertEqual(
            omar["confusion"],
            [
                {
                    "final": "negative",
                    "chose": "neutral",
                    "count": 2,
                    "task_ids": ["5", "6"],
                },
                {
                    "final": "positive",
                    "chose": "neutral",
                    "count": 1,
                    "task_ids": ["7"],
                },
            ],
        )
        self.assertEqual(
            sara["confusion"],
            [{"final": "negative", "chose": "neutral", "count": 1, "task_ids": ["8"]}],
        )
        # Cancelled and single-labeled counts stay separate from errors.
        self.assertEqual(sara["submitted"], 11)
        self.assertEqual(sara["cancelled"], 1)
        self.assertEqual(omar["submitted"], 11)
        self.assertEqual(omar["cancelled"], 0)
        self.assertEqual(
            quality["per_label_final"], {"positive": 4, "negative": 5, "neutral": 1}
        )
        # Tasks 11 and 12 have one label each and no final label yet.
        self.assertEqual(quality["final_total"], 10)
        self.assertEqual(quality["no_final_counts"], {"single label not accepted": 2})

    def test_adjudication_requires_a_reason(self) -> None:
        items = self.store.list_items(self.batch_id)
        with self.assertRaises(StoreError):
            self.store.adjudicate(
                items[4]["id"],
                [{"label": "negative", "bbox": None, "coord": None}],
                "  ",
                "Layla",
            )

    def test_accept_single_labeled_tasks_explicitly(self) -> None:
        accepted = self.store.accept_all_singles(
            self.batch_id, "Layla", "Single-labeled tail accepted for delivery."
        )
        self.assertEqual(accepted, ["11", "12"])
        quality = self.store.quality(self.batch_id)
        self.assertEqual(quality["final_counts"].get("single-labeled"), 2)


class AssignmentAndReworkTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        content = (FIXTURES / "clean/tasks.csv").read_text(encoding="utf-8")
        from labelward.importers import parse_csv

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
            annotator_map=NAMES,
        )
        self.batch_id, _ = self.store.create_batch_from_import(
            "CSV batch", "classification", LABELS, "csv", result
        )
        self.sara, _ = self.store.add_labeler("Sara")
        self.omar, _ = self.store.add_labeler("Omar")

    def tearDown(self) -> None:
        self.store.close()

    def test_overlap_must_be_chosen(self) -> None:
        with self.assertRaises(StoreError):
            self.store.assign_batch(
                self.batch_id, [self.sara["id"], self.omar["id"]], ""
            )

    def test_assignment_fills_gaps_and_double_labels_the_overlap(self) -> None:
        outcome = self.store.assign_batch(
            self.batch_id, [self.sara["id"], self.omar["id"]], 2
        )
        # 6 tasks, 2 already single-labeled; overlap of 2 spread evenly.
        self.assertEqual(outcome["overlap_items"], ["C-01", "C-04"])
        quality = self.store.quality(self.batch_id)
        for state in quality["states"]:
            open_or_done = [
                a for a in state["assignments"] if a["status"] != "cancelled"
            ]
            expected = 2 if state["item"]["external_id"] in ("C-01", "C-04") else 1
            self.assertEqual(len(open_or_done), expected, state["item"])

    def test_labeler_queue_never_shows_the_other_answer(self) -> None:
        self.store.assign_batch(self.batch_id, [self.sara["id"], self.omar["id"]], 6)
        queue = self.store.assignments_for_labeler(self.omar["id"])
        for assignment in queue:
            self.assertNotIn("label", assignment)
            detail = self.store.get_assignment(assignment["id"])
            # Only Omar's own submission, never Sara's.
            if detail["submission"]:
                self.assertEqual(detail["submission"]["labeler_id"], self.omar["id"])

    def test_rework_round_trip_keeps_history(self) -> None:
        self.store.assign_batch(self.batch_id, [self.sara["id"], self.omar["id"]], 0)
        queue = [
            a
            for a in self.store.assignments_for_labeler(self.sara["id"])
            if a["status"] == "pending"
        ]
        assignment = queue[0]
        self.store.submit(
            assignment["id"], [{"label": "neutral", "bbox": None, "coord": None}]
        )
        with self.assertRaises(StoreError):
            self.store.request_rework(assignment["id"], "", "Layla")
        self.store.request_rework(
            assignment["id"], "Complaints are negative, not neutral.", "Layla"
        )
        detail = self.store.get_assignment(assignment["id"])
        self.assertEqual(detail["status"], "rework")
        self.assertEqual(
            detail["open_rework"]["reason"], "Complaints are negative, not neutral."
        )
        state = self.store.item_state(assignment["item_id"])
        self.assertEqual(state["no_final_reason"], "rework open")
        self.store.submit(
            assignment["id"], [{"label": "negative", "bbox": None, "coord": None}]
        )
        detail = self.store.get_assignment(assignment["id"])
        self.assertEqual(detail["status"], "submitted")
        self.assertEqual(detail["submission"]["label"], "negative")
        self.assertEqual(detail["submission"]["revision"], 2)
        history = self.store.db.execute(
            "SELECT label FROM submission_history"
        ).fetchall()
        self.assertEqual([h["label"] for h in history], ["neutral"])


class QualityBarTest(unittest.TestCase):
    def test_no_bar_no_automatic_send_back(self) -> None:
        store = Store(":memory:")
        batch_id, _ = import_clean(store)
        with self.assertRaises(StoreError):
            store.send_back_below_bar(batch_id, "fix it", "Layla")
        items = {i["external_id"]: i for i in store.list_items(batch_id)}
        for external_id, (label, reason) in ADJUDICATIONS.items():
            store.adjudicate(
                items[external_id]["id"],
                [{"label": label, "bbox": None, "coord": None}],
                reason,
                "Layla",
            )
        store.set_quality_bar(batch_id, 80, "Layla")
        sent = store.send_back_below_bar(
            batch_id,
            "Neutral is not a complaint; re-read the guidelines.",
            "Layla",
        )
        # Omar matched 7/10 = 70% < 80%: his 3 wrong tasks go back.
        # Sara matched 9/10 = 90%: nothing of hers goes back.
        self.assertEqual(sorted(s["external_id"] for s in sent), ["5", "6", "7"])
        self.assertTrue(all(s["labeler"] == "Omar" for s in sent))
        store.close()


class CocoStoreTest(unittest.TestCase):
    def test_coco_batch_is_detection_with_category_labels(self) -> None:
        store = Store(":memory:")
        content = (FIXTURES / "clean/coco.json").read_text(encoding="utf-8")
        result = parse_coco(content, existing_annotator="Sara")
        batch_id, _ = store.create_batch_from_import(
            "Street scenes",
            "detection",
            None,
            "coco",
            result,
            box_coord="pixels",
        )
        batch = store.get_batch(batch_id)
        self.assertEqual(batch["label_set"], ["person", "car", "bicycle"])
        quality = store.quality(batch_id)
        self.assertEqual(quality["items_total"], 3)
        self.assertIsNone(quality["alpha"])
        store.close()

    def test_empty_import_creates_no_batch_but_keeps_the_report(self) -> None:
        store = Store(":memory:")
        from labelward.importers import parse_label_studio as parse_ls

        result = parse_ls("[]", LABELS, annotator_map=NAMES)
        batch_id, report_id = store.create_batch_from_import(
            "Empty", "classification", LABELS, "label_studio", result
        )
        self.assertIsNone(batch_id)
        report = store.get_import_report(report_id)
        self.assertEqual(report["records_imported"], 0)
        self.assertTrue(report["errors"])
        store.close()


if __name__ == "__main__":
    unittest.main()
