"""Detection batches must not print false agreement counts.

Detection (box) batches once printed false agreement counts — "0
double-labeled tasks finished by both" when 3 had finished — on the
agreement screen and in the delivered quality report (MD and JSON).
Kappa/alpha/raw label agreement are nominal-label measures and no
box-match rule is claimed, so the wording must say the measures are
not computed for boxes, with the true double-finished count, plus an
exact box-set match count labelled as exact match only.

"""

import json
import pathlib
import unittest

from labelward import exporters
from labelward.importers import parse_coco
from labelward.store import Store
from tests.http_helper import HttpDay
from tests.test_store import import_clean

FIXTURES = pathlib.Path(__file__).resolve().parent.parent / "fixtures"


def import_coco_double_finished(store: Store) -> int:
    """Clean COCO fixture, both labelers finished on all 3 images."""
    content = (FIXTURES / "clean/coco.json").read_text(encoding="utf-8")
    result = parse_coco(content, existing_annotator="Sara")
    batch_id: int | None
    batch_id, _ = store.create_batch_from_import(
        "Street scenes",
        "detection",
        None,
        "coco",
        result,
        box_coord="pixels",
    )
    if batch_id is None:
        raise AssertionError("clean COCO import created no batch")
    sara, _ = store.add_labeler("Sara")
    omar, _ = store.add_labeler("Omar")
    store.assign_batch(batch_id, [sara["id"], omar["id"]], 3)
    for assignment in store.assignments_for_labeler(omar["id"]):
        store.submit(
            assignment["id"],
            [
                {"label": "person", "bbox": [100, 80, 60, 200], "coord": "pixels"},
            ],
        )
    return batch_id


class DetectionAgreementWordingTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.batch_id = import_coco_double_finished(self.store)

    def tearDown(self) -> None:
        self.store.close()

    def test_store_counts_are_true(self) -> None:
        quality = self.store.quality(self.batch_id)
        self.assertEqual(quality["double_finished"], 3)
        self.assertEqual(quality["task_type"], "detection")
        # Omar's single box never equals Sara's box set exactly.
        self.assertEqual(quality["exact_box_set_compared"], 3)
        self.assertEqual(quality["exact_box_set_matched"], 0)
        self.assertEqual(quality["original"]["exact_box_set_compared"], 3)

    def test_quality_report_md_states_no_false_count(self) -> None:
        report = exporters.quality_report(self.store, self.batch_id).decode("utf-8")
        self.assertIn("Double-labeled tasks finished by both: 3", report)
        self.assertIn("not computed for box", report)
        self.assertIn("Exact box-set match", report)
        self.assertIn("0/3", report)
        self.assertNotIn("(0 double-labeled", report)
        self.assertNotIn("undefined (no double-labeled tasks finished by both)", report)
        self.assertNotIn("no agreement measurable yet", report)
        self.assertNotIn(": None", report)

    def test_quality_report_json_states_no_false_count(self) -> None:
        payload = json.loads(
            exporters.quality_report_json(self.store, self.batch_id).decode("utf-8")
        )
        for key in ("agreement_original", "agreement_current"):
            agreement = payload[key]
            self.assertEqual(agreement["double_finished"], 3)
            self.assertEqual(agreement["task_type"], "detection")
            self.assertFalse(agreement["agreement_measures_computed"])
            self.assertIn("not computed for box", agreement["agreement_measures_note"])
            self.assertEqual(
                agreement["exact_box_set_match"],
                {"matched": 0, "compared": 3},
            )

    def test_agreement_screen_states_no_false_count(self) -> None:
        day = HttpDay()
        try:
            batch_id = import_coco_double_finished(day.store)
            status, page = day.get(f"/batch/{batch_id}/disagreements")
            self.assertEqual(status, 200)
            self.assertIn("Double-labeled tasks finished by both: 3", page)
            self.assertIn("not computed for box", page)
            self.assertIn("Exact box-set match", page)
            self.assertNotIn("(0 double-labeled", page)
            self.assertNotIn(
                "undefined (no double-labeled tasks finished by both)", page
            )
            self.assertNotIn("no agreement measurable yet", page)
            self.assertNotIn("No pair of labelers shares a finished task", page)
        finally:
            day.close()

    def test_classification_wording_unchanged(self) -> None:
        store = Store(":memory:")
        try:
            batch_id, _ = import_clean(store)
            report = exporters.quality_report(store, batch_id).decode("utf-8")
            self.assertIn("Double-labeled tasks finished by both: 10", report)
            self.assertIn("Raw agreement: 6/10 = 0.6000", report)
            self.assertIn("Cohen's kappa", report)
            self.assertIn("0.4118", report)
            self.assertIn(
                "Krippendorff's alpha (nominal), all labelers: 0.4286", report
            )
            self.assertNotIn("not computed for box", report)
            payload = json.loads(
                exporters.quality_report_json(store, batch_id).decode("utf-8")
            )
            agreement = payload["agreement_current"]
            self.assertEqual(agreement["task_type"], "classification")
            self.assertTrue(agreement["agreement_measures_computed"])
            self.assertEqual(agreement["double_finished"], 10)
        finally:
            store.close()


if __name__ == "__main__":
    unittest.main()
