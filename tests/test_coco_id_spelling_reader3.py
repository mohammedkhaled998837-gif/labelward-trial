"""COCO ids: 539 and "539" are one id, in every reference.

Hand expectation: an annotation naming image "1" and category
"2" belongs to image 1 and category 2 (the id rule _id_text
states), so it imports once with label cat. A second category
spelled "2" is the same category id as 2 and is rejected as a
duplicate, and a second annotation spelled "3" is the same
annotation id as 3, so only the first of the two imports.
"""

import json
import unittest

from labelward.import_coco import parse_coco


def _file(categories: list[object], annotations: list[object]) -> str:
    return json.dumps(
        {
            "images": [{"id": 1, "file_name": "a.jpg", "width": 100, "height": 100}],
            "categories": categories,
            "annotations": annotations,
        }
    )


class CocoIdSpellingTest(unittest.TestCase):
    def test_string_reference_matches_number_id(self) -> None:
        result = parse_coco(
            _file(
                [{"id": 2, "name": "cat"}],
                [
                    {
                        "id": 3,
                        "image_id": "1",
                        "category_id": "2",
                        "bbox": [0, 0, 10, 10],
                        "area": 100,
                        "iscrowd": 0,
                    }
                ],
            ),
            existing_annotator="Mona",
        )
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["annotations_imported"], 1)
        self.assertEqual(result["items"][0]["annotations"][0]["label"], "cat")

    def test_duplicate_id_spellings_rejected(self) -> None:
        categories = parse_coco(
            _file([{"id": 2, "name": "cat"}, {"id": "2", "name": "dog"}], []),
            existing_annotator="Mona",
        )
        self.assertEqual(categories["labels_from_file"], ["cat"])
        self.assertTrue(
            any("duplicate category id" in error for error in categories["errors"])
        )
        annotations = parse_coco(
            _file(
                [{"id": 2, "name": "cat"}],
                [
                    {
                        "id": 3,
                        "image_id": 1,
                        "category_id": 2,
                        "bbox": [0, 0, 10, 10],
                    },
                    {
                        "id": "3",
                        "image_id": 1,
                        "category_id": 2,
                        "bbox": [20, 20, 10, 10],
                    },
                ],
            ),
            existing_annotator="Mona",
        )
        self.assertEqual(annotations["annotations_imported"], 1)
        self.assertTrue(
            any("duplicate annotation id" in error for error in annotations["errors"])
        )


if __name__ == "__main__":
    unittest.main()
