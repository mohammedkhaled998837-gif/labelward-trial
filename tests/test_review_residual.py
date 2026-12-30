"""Detection finals are named as box sets everywhere.

The same false/``None`` class must not survive in detection
finals: the disagreement
screen said "adjudicated: None", the MD quality report said "final
label `None`" for an accepted single, and detection profiles and
per-label final counts claimed there were no finals once final box
sets existed. Detection finals must be named as box sets everywhere
(screen, MD, JSON), profile match and per-label final counts must be
stated as not computed for boxes with true counts, and classification
wording must stay unchanged.
"""

import json
import pathlib
import unittest
from collections.abc import Callable

from labelward import exporters
from labelward.importers import parse_coco
from labelward.store import Store, StoreError
from labelward.store_batches_types import ItemRow
from labelward.store_common import Annotation
from tests.http_helper import HttpDay
from tests.test_review_blocker import import_coco_double_finished
from tests.test_store import import_clean

FIXTURES = pathlib.Path(__file__).resolve().parent.parent / "fixtures"

FINAL_BOXES: list[Annotation] = [
    {"label": "person", "bbox": [100.0, 80.0, 60.0, 200.0], "coord": "pixels"},
    {"label": "car", "bbox": [250.0, 200.0, 180.0, 200.0], "coord": "pixels"},
]

# The shared import helpers live in sibling test modules that are not
# annotated yet; name their real contract here so calls stay checked.
_import_coco_double_finished: Callable[[Store], int] = import_coco_double_finished
_import_clean: Callable[[Store], tuple[int, int]] = import_clean


def adjudicate_first_task(store: Store, batch_id: int) -> ItemRow:
    item = store.list_items(batch_id)[0]
    store.adjudicate(
        item["id"],
        [dict(a) for a in FINAL_BOXES],
        "Sara right",
        "QA lead",
    )
    return item


def import_coco_single(store: Store) -> int:
    """Clean COCO fixture as imported: Sara's boxes, nobody assigned."""
    content = (FIXTURES / "clean/coco.json").read_text(encoding="utf-8")
    result = parse_coco(content, existing_annotator="Sara")
    batch_id: int | None
    batch_id, _ = store.create_batch_from_import(
        "Street scenes single",
        "detection",
        None,
        "coco",
        result,
        box_coord="pixels",
    )
    if batch_id is None:
        raise AssertionError("import created no batch")
    return batch_id


class DetectionFinalsWordingTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.batch_id = _import_coco_double_finished(self.store)
        self.item = adjudicate_first_task(self.store, self.batch_id)

    def tearDown(self) -> None:
        self.store.close()

    def test_disagreement_screen_names_final_box_set(self) -> None:
        day = HttpDay()
        try:
            batch_id = _import_coco_double_finished(day.store)
            adjudicate_first_task(day.store, batch_id)
            status, page = day.get(f"/batch/{batch_id}/disagreements")
            self.assertEqual(status, 200)
            self.assertNotIn("adjudicated: None", page)
            self.assertIn("adjudicated: person", page)
            self.assertIn("car", page)
            self.assertIn("Sara right", page)
        finally:
            day.close()

    def test_tasks_and_task_screens_name_final_box_set(self) -> None:
        day = HttpDay()
        try:
            batch_id = _import_coco_double_finished(day.store)
            item = adjudicate_first_task(day.store, batch_id)
            status, page = day.get(f"/batch/{batch_id}/items")
            self.assertEqual(status, 200)
            self.assertIn("person [100.0, 80.0, 60.0, 200.0]", page)
            status, page = day.get(f"/item/{item['id']}")
            self.assertEqual(status, 200)
            self.assertIn("Final box set:", page)
            self.assertIn("person [100.0, 80.0, 60.0, 200.0]", page)
            self.assertNotIn("Final label: <strong>boxes", page)
        finally:
            day.close()

    def test_md_profiles_and_final_counts_are_true(self) -> None:
        report = exporters.quality_report(self.store, self.batch_id).decode("utf-8")
        self.assertIn("- Adjudicated: 1", report)
        self.assertIn("Final box sets decided: 1", report)
        self.assertIn("Final boxes `person`: 1", report)
        self.assertIn("Final boxes `car`: 1", report)
        self.assertNotIn("Final label `person`: 0", report)
        self.assertNotIn("no final labels to compare against yet", report)
        self.assertNotIn("matches final label", report)
        self.assertIn(
            "profile match against final box sets is not computed",
            report,
        )
        self.assertNotIn("None", report)

    def test_quality_screen_profiles_are_true(self) -> None:
        day = HttpDay()
        try:
            batch_id = _import_coco_double_finished(day.store)
            adjudicate_first_task(day.store, batch_id)
            status, page = day.get(f"/batch/{batch_id}/quality")
            self.assertEqual(status, 200)
            self.assertNotIn("no final labels to compare against yet", page)
            self.assertNotIn("no errors against final labels", page)
            self.assertIn(
                "profile match against final box sets is not computed",
                page,
            )
            self.assertIn("Final box sets decided: 1", page)
        finally:
            day.close()

    def test_json_finals_are_true(self) -> None:
        payload = json.loads(
            exporters.quality_report_json(self.store, self.batch_id).decode("utf-8")
        )
        # Per-label final counts are a classification notion; for boxes
        # they must not read as true zeros beside a decided final.
        self.assertIsNone(payload["per_label_final"])
        self.assertEqual(payload["final_box_counts_by_label"]["person"], 1)
        self.assertEqual(payload["final_box_counts_by_label"]["car"], 1)
        self.assertEqual(payload["final_box_sets_decided"], 1)
        self.assertFalse(payload["per_labeler_final_match_computed"])
        self.assertIn("not computed", payload["per_labeler_final_match_note"])
        adjudication = payload["adjudications"][0]
        self.assertIsNone(adjudication["final_label"])
        self.assertEqual(
            [a["label"] for a in adjudication["final_annotations"]],
            ["person", "car"],
        )

    def test_changed_adjudication_event_names_boxes_not_none(self) -> None:
        self.store.adjudicate(
            self.item["id"],
            [dict(FINAL_BOXES[0])],
            "person only on a second look",
            "QA lead",
        )
        details = " ".join(
            e["detail"] or "" for e in self.store.list_events(self.batch_id, 200)
        )
        self.assertNotIn("None", details)
        self.assertIn("person", details)


class DetectionSingleLabeledWordingTest(unittest.TestCase):
    def test_md_and_json_name_final_box_set(self) -> None:
        store = Store(":memory:")
        try:
            batch_id = import_coco_single(store)
            item = store.list_items(batch_id)[0]
            store.accept_single(item["id"], "QA lead", "checked alone")
            report = exporters.quality_report(store, batch_id).decode("utf-8")
            self.assertNotIn("final label `None`", report)
            self.assertIn("final box set person", report)
            self.assertIn("checked alone", report)
            payload = json.loads(
                exporters.quality_report_json(store, batch_id).decode("utf-8")
            )
            single = payload["single_labeled_tasks"][0]
            self.assertIsNone(single["final_label"])
            self.assertEqual(
                [a["label"] for a in single["final_annotations"]],
                ["person", "car"],
            )
        finally:
            store.close()


class EmptyBoxSetWordingTest(unittest.TestCase):
    def test_empty_box_set_refusal_names_boxes(self) -> None:
        store = Store(":memory:")
        try:
            batch_id = import_coco_single(store)
            sara, _ = store.add_labeler("Sara")
            omar, _ = store.add_labeler("Omar")
            store.assign_batch(batch_id, [sara["id"], omar["id"]], 3)
            pending = store.assignments_for_labeler(omar["id"])[0]
            with self.assertRaises(StoreError) as caught:
                store.submit(pending["id"], [])
            message = str(caught.exception)
            self.assertIn("box", message)
            self.assertNotIn("choose a label", message)
        finally:
            store.close()

    def test_quality_bar_refused_for_box_batches(self) -> None:
        # The bar is a percent match with the final label; profile
        # match is not computed for boxes, so setting or using a bar
        # there would silently send nothing back.
        store = Store(":memory:")
        try:
            batch_id = _import_coco_double_finished(store)
            adjudicate_first_task(store, batch_id)
            with self.assertRaises(StoreError) as caught:
                store.set_quality_bar(batch_id, 80, "QA lead")
            self.assertIn("not computed", str(caught.exception))
        finally:
            store.close()


class DetectionNoFinalWordingTest(unittest.TestCase):
    def test_no_final_reasons_name_boxes(self) -> None:
        store = Store(":memory:")
        try:
            batch_id = import_coco_single(store)
            quality = store.quality(batch_id)
            self.assertEqual(
                quality["no_final_counts"],
                {"single box set not accepted": 3},
            )
            item = store.list_items(batch_id)[0]
            with self.assertRaises(StoreError) as caught:
                store.adjudicate(item["id"], [dict(FINAL_BOXES[0])], "", "QA lead")
            self.assertIn("final box set", str(caught.exception))
            self.assertNotIn("final label", str(caught.exception))
        finally:
            store.close()


class DetectionFinalLabelSetTest(unittest.TestCase):
    def test_label_used_in_final_boxes_cannot_be_removed(self) -> None:
        store = Store(":memory:")
        try:
            batch_id = _import_coco_double_finished(store)
            adjudicate_first_task(store, batch_id)
            with self.assertRaises(StoreError):
                store.remove_label(batch_id, "car")
            self.assertIn("car", store.get_batch(batch_id)["label_set"])
        finally:
            store.close()

    def test_renaming_label_renames_final_boxes(self) -> None:
        store = Store(":memory:")
        try:
            batch_id = _import_coco_double_finished(store)
            item = adjudicate_first_task(store, batch_id)
            store.rename_label(batch_id, "car", "vehicle")
            final = store.item_state(item["id"])["final"]
            self.assertEqual(
                [a["label"] for a in final["annotations"]],
                ["person", "vehicle"],
            )
        finally:
            store.close()


class ClassificationGuardTest(unittest.TestCase):
    def test_classification_finals_wording_unchanged(self) -> None:
        store = Store(":memory:")
        try:
            batch_id, _ = _import_clean(store)
            report = exporters.quality_report(store, batch_id).decode("utf-8")
            self.assertIn("## Final labels", report)
            self.assertIn("matches final label", report)
            self.assertIn("- Final label `positive`:", report)
            self.assertNotIn("Final box", report)
            self.assertNotIn("not computed for box", report)
            payload = json.loads(
                exporters.quality_report_json(store, batch_id).decode("utf-8")
            )
            self.assertIsInstance(payload["per_label_final"], dict)
            self.assertTrue(payload["per_labeler_final_match_computed"])
            self.assertIsNone(payload["final_box_counts_by_label"])
        finally:
            store.close()


if __name__ == "__main__":
    unittest.main()
