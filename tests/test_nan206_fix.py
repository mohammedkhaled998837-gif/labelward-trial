from __future__ import annotations

import math
import pathlib
import unittest
from typing import TYPE_CHECKING

from labelward.importers import parse_coco
from labelward.store import Store, StoreError

if TYPE_CHECKING:
    from labelward.store_batches_assign import LabelerQueueRow

FIXTURES = pathlib.Path(__file__).resolve().parent.parent / "fixtures"


def coco_with_bbox(bbox_literal: str) -> str:
    return (
        '{"images":[{"id":1,"file_name":"a.jpg","width":640,"height":480}],'
        '"categories":[{"id":1,"name":"person"}],'
        '"annotations":[{"id":1,"image_id":1,"category_id":1,'
        f'"bbox":{bbox_literal},"area":100,"iscrowd":0}}]}}'
    )


class NonFiniteBoxTest(unittest.TestCase):
    def test_coco_nan_and_infinity_boxes_rejected_named(self) -> None:
        for literal in (
            "[NaN,1,10,10]",
            "[1,Infinity,10,10]",
            "[1,1,-Infinity,10]",
            "[1,1,10,1e999]",
        ):
            result = parse_coco(coco_with_bbox(literal), existing_annotator="Sara")
            self.assertTrue(result["errors"], literal)
            self.assertIn("finite", " ".join(result["errors"]), literal)
            kept = [a for item in result["items"] for a in item["annotations"]]
            self.assertEqual(kept, [], literal)

    def test_coco_finite_box_still_imports(self) -> None:
        result = parse_coco(coco_with_bbox("[1,2,10,10]"), existing_annotator="Sara")
        self.assertEqual(result["errors"], [])
        self.assertEqual(
            result["items"][0]["annotations"][0]["bbox"], [1.0, 2.0, 10.0, 10.0]
        )

    def _detection_store(self) -> tuple[Store, int, LabelerQueueRow]:
        store = Store(":memory:")
        content = (FIXTURES / "clean/coco.json").read_text(encoding="utf-8")
        result = parse_coco(content, existing_annotator="Sara")
        batch_id, _ = store.create_batch_from_import(
            "Street scenes", "detection", None, "coco", result, box_coord="pixels"
        )
        sara, _ = store.add_labeler("Sara")
        omar, _ = store.add_labeler("Omar")
        store.assign_batch(batch_id, [sara["id"], omar["id"]], 3)
        assignment = store.assignments_for_labeler(omar["id"])[0]
        return store, batch_id, assignment

    def test_submit_and_adjudicate_non_finite_refused(self) -> None:
        store, batch_id, assignment = self._detection_store()
        for bad in (math.nan, math.inf, -math.inf):
            with self.assertRaises(StoreError) as ctx:
                store.submit(
                    assignment["id"],
                    [{"label": "person", "bbox": [bad, 10, 20, 30], "coord": "pixels"}],
                )
            self.assertIn("finite", str(ctx.exception))
        store.submit(
            assignment["id"],
            [{"label": "person", "bbox": [10, 10, 20, 30], "coord": "pixels"}],
        )
        item_id = assignment["item_id"]
        with self.assertRaises(StoreError) as ctx:
            store.adjudicate(
                item_id,
                [
                    {
                        "label": "person",
                        "bbox": [math.nan, 10, 20, 30],
                        "coord": "pixels",
                    }
                ],
                "final",
                "QA lead",
            )
        self.assertIn("finite", str(ctx.exception))
        state = store.quality(batch_id)["states"][0]
        self.assertIsNone(state["adjudication"])
        store.close()

    def test_quality_bar_nan_refused(self) -> None:
        from labelward.importers import parse_label_studio

        store = Store(":memory:")
        content = (FIXTURES / "clean/label-studio-export.json").read_text(
            encoding="utf-8"
        )
        labels = ["positive", "negative", "neutral"]
        result = parse_label_studio(
            content,
            labels,
            annotator_map={"11": "Sara", "12": "Omar"},
            date_field="received_date",
        )
        batch_id, _ = store.create_batch_from_import(
            "Support",
            "classification",
            labels,
            "label_studio",
            result,
            content_hash="nan213",
        )
        for bad in (math.nan, math.inf, "nan", "inf"):
            with self.assertRaises(StoreError):
                store.set_quality_bar(batch_id, bad, "QA lead")
        store.set_quality_bar(batch_id, 80, "QA lead")
        store.close()


if __name__ == "__main__":
    unittest.main()
