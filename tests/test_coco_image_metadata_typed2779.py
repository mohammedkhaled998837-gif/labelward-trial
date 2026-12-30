"""COCO image metadata refusal names the nested field path.

The metadata guard itself is covered by the top-level cases;
what is distinct here is that a control character nested in a
list or object is refused naming its full field path
(tags[2], owner.name), not only the top-level field.
"""

import json
import unittest

from labelward.importers import parse_coco


def coco(images: list[dict[str, object]]) -> str:
    return json.dumps(
        {
            "images": images,
            "annotations": [
                {
                    "id": index,
                    "image_id": image["id"],
                    "category_id": 1,
                    "bbox": [0, 0, 10, 10],
                }
                for index, image in enumerate(images, start=1)
            ],
            "categories": [{"id": 1, "name": "cat"}],
        }
    )


class CocoImageMetadataPathTest(unittest.TestCase):
    def test_nested_control_named_by_path(self) -> None:
        # Hand-calculated: 2 records read, 0 items, 2 rejected;
        # 2 annotations read, 0 imported, 2 rejected; errors
        # name tags[2] U+000C and owner.name U+0001.
        result = parse_coco(
            coco(
                [
                    {"id": 1, "file_name": "a.jpg", "tags": ["ok", "bad\x0c"]},
                    {
                        "id": 2,
                        "file_name": "b.jpg",
                        "owner": {"name": "Sara\x01"},
                    },
                ]
            ),
            existing_annotator="Sara",
        )
        errors = "\n".join(result["errors"])
        self.assertEqual(result["records_read"], 2)
        self.assertEqual(result["items"], [])
        self.assertEqual(result["records_rejected"], 2)
        self.assertEqual(result["annotations_imported"], 0)
        self.assertEqual(result["annotations_rejected"], 2)
        self.assertIn("metadata tags[2] contains control character U+000C", errors)
        self.assertIn("metadata owner.name contains control character U+0001", errors)


if __name__ == "__main__":
    unittest.main()
