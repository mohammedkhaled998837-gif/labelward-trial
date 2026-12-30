"""COCO category names are read as written in the file.

Categories become the batch label set when the lead leaves it
empty. A name carrying a whitespace control character (VT/FF/NEL)
used to canonicalise to the clean label and import as a label
nobody wrote cleanly; an internal control character was stored
invisibly; a spaces-only name canonicalised to an empty label
dropped later in silence. Each such category is rejected naming
its record number (and the U+XXXX code), annotations on it are
rejected as matching no category, and clean, tabbed, and Arabic
category names import as before.
"""

import json
import unittest

from labelward.importers import parse_coco
from labelward.store import Store


def coco(categories: list[dict[str, object]]) -> str:
    return json.dumps(
        {
            "images": [
                {"id": 1, "file_name": "a.jpg", "width": 100, "height": 100},
                {"id": 2, "file_name": "b.jpg", "width": 100, "height": 100},
            ],
            "annotations": [
                {
                    "id": 11,
                    "image_id": 1,
                    "category_id": 1,
                    "bbox": [1, 2, 10, 10],
                },
                {
                    "id": 12,
                    "image_id": 2,
                    "category_id": 2,
                    "bbox": [3, 4, 10, 10],
                },
                {
                    "id": 13,
                    "image_id": 2,
                    "category_id": 4,
                    "bbox": [5, 6, 10, 10],
                },
            ],
            "categories": categories,
        }
    )


class CocoCategoryTypedTest(unittest.TestCase):
    def test_control_and_blank_categories_rejected_by_record(self) -> None:
        # Hand-calculated: categories 1 cat and 4 bird stand; 2
        # (dog + VT) and 3 (spaces only) are rejected. Annotations
        # read 3 = imported 2 (cat, bird) + rejected 1 (dog box
        # matches no category). Records: 2 images imported.
        result = parse_coco(
            coco(
                [
                    {"id": 1, "name": "cat"},
                    {"id": 2, "name": "dog\x0b"},
                    {"id": 3, "name": "   "},
                    {"id": 4, "name": "طائر"},
                ]
            ),
            existing_annotator="Sara",
        )
        self.assertEqual(result["labels_from_file"], ["cat", "طائر"])
        errors = "\n".join(result["errors"])
        self.assertIn("category 2", errors)
        self.assertIn("U+000B", errors)
        self.assertIn("category 3", errors)
        self.assertIn("blank", errors)
        self.assertEqual(len(result["items"]), 2)
        self.assertEqual(result["records_rejected"], 0)
        self.assertEqual(result["annotations_read"], 3)
        self.assertEqual(result["annotations_imported"], 2)
        self.assertEqual(result["annotations_rejected"], 1)
        labels = [
            ann["label"] for item in result["items"] for ann in item["annotations"]
        ]
        self.assertEqual(sorted(labels), ["cat", "طائر"])

        store = Store(":memory:")
        self.addCleanup(store.close)
        batch_id, _report_id = store.create_batch_from_import(
            "street", "detection", None, "coco", result, box_coord="pixels"
        )
        self.assertIsNotNone(batch_id)
        self.assertEqual(len(store.list_items(batch_id or 0)), 2)
        batch = store.get_batch(batch_id or 0)
        if batch is None:
            raise AssertionError("batch vanished")
        self.assertEqual(list(batch["label_set"]), ["cat", "طائر"])

    def test_internal_control_rejected_tab_and_arabic_pass(self) -> None:
        result = parse_coco(
            coco(
                [
                    {"id": 1, "name": "ca\x01t"},
                    {"id": 2, "name": "dog"},
                    {"id": 4, "name": "طائر\tكبير"},
                ]
            ),
            existing_annotator="Sara",
        )
        self.assertEqual(result["labels_from_file"], ["dog", "طائر كبير"])
        errors = "\n".join(result["errors"])
        self.assertIn("category 1", errors)
        self.assertIn("U+0001", errors)
        self.assertEqual(result["annotations_read"], 3)
        self.assertEqual(result["annotations_imported"], 2)
        self.assertEqual(result["annotations_rejected"], 1)


if __name__ == "__main__":
    unittest.main()
