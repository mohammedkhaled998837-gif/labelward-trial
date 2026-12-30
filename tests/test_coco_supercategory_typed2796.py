"""COCO category supercategories are read as written in the file.

A real COCO file groups categories under a supercategory (cat and
dog under "animal"). It used to be dropped in silence: never
stored, written empty in a COCO delivery, and nothing told the
lead part of the file was set aside, while a non-text value or a
control character in it was not even read. A present supercategory
that is not text, or carries a control character except tab,
rejects that category naming its record number and the typed
value or U+XXXX code, and its boxes are rejected as matching no
category. A clean non-blank supercategory imports as before and
is named in one summary warning as set aside, because the label
set stores category names only. Blank (the empty value a COCO
delivery itself writes), absent, and null import as before with
no warning.
"""

import json
import unittest

from labelward.importers import parse_coco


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


class CocoSupercategoryTypedTest(unittest.TestCase):
    def test_poisoned_supercategories_rejected_by_record(self) -> None:
        # Hand-calculated: all four categories are rejected, so no
        # labels come from the file and all 3 boxes are rejected as
        # matching no category. Both images still import.
        result = parse_coco(
            coco(
                [
                    {"id": 1, "name": "cat", "supercategory": "animal\x0b"},
                    {"id": 2, "name": "dog", "supercategory": 42},
                    {"id": 3, "name": "fish", "supercategory": ["animal"]},
                    {"id": 4, "name": "bird", "supercategory": True},
                ]
            ),
            existing_annotator="Sara",
        )
        self.assertEqual(result["labels_from_file"], [])
        errors = "\n".join(result["errors"])
        self.assertIn("category 1", errors)
        self.assertIn("supercategory", errors)
        self.assertIn("U+000B", errors)
        self.assertIn("category 2", errors)
        self.assertIn("42", errors)
        self.assertIn("category 3", errors)
        self.assertIn("category 4", errors)
        self.assertIn("True", errors)
        self.assertEqual(len(result["items"]), 2)
        self.assertEqual(result["annotations_read"], 3)
        self.assertEqual(result["annotations_imported"], 0)
        self.assertEqual(result["annotations_rejected"], 3)
        self.assertEqual([w for w in result["warnings"] if "supercategor" in w], [])

    def test_clean_supercategories_named_set_aside_once(self) -> None:
        # Hand-calculated: five categories import (cat, dog, bird,
        # fish, frog); the 3 boxes on cat/dog/bird import. Two
        # non-blank supercategories (animal, padded Arabic) are
        # set aside and named in exactly one warning; blank,
        # absent, and null draw none.
        result = parse_coco(
            coco(
                [
                    {"id": 1, "name": "cat", "supercategory": "animal"},
                    {"id": 2, "name": "dog", "supercategory": " حيوان\t"},
                    {"id": 4, "name": "bird", "supercategory": ""},
                    {"id": 5, "name": "fish"},
                    {"id": 6, "name": "frog", "supercategory": None},
                ]
            ),
            existing_annotator="Sara",
        )
        self.assertEqual(
            result["labels_from_file"], ["cat", "dog", "bird", "fish", "frog"]
        )
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["annotations_imported"], 3)
        self.assertEqual(result["annotations_rejected"], 0)
        named = [w for w in result["warnings"] if "supercategor" in w]
        self.assertEqual(len(named), 1)
        self.assertIn("2", named[0])
        self.assertIn("set aside", named[0])


if __name__ == "__main__":
    unittest.main()
