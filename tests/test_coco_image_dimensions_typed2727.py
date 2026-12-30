"""COCO image dimensions are read as written in the file.

A present-but-unusable ``width``/``height`` used to draw only a
warning while the image imported with both dimensions silently
dropped — including a clean companion — and a lone dimension
imported half a size. A present dimension must be a finite JSON
number above 0 and must come with its companion; anything else
rejects the image record naming the field and the typed value,
and its annotations are rejected as matching no imported image.
Both absent stays absent; a clean pair imports exactly.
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


class CocoImageDimensionsTypedTest(unittest.TestCase):
    def test_poisoned_dimensions_rejected_named(self) -> None:
        # Hand-calculated: 6 image records read, 0 items, 6 records
        # rejected; 6 annotations read, 0 imported, 6 rejected as
        # matching no imported image; each dimension error names
        # its field and typed value.
        result = parse_coco(
            coco(
                [
                    {"id": 1, "file_name": "a.jpg", "width": "800", "height": 600},
                    {"id": 2, "file_name": "b.jpg", "width": 800, "height": True},
                    {"id": 3, "file_name": "c.jpg", "width": 0, "height": 600},
                    {"id": 4, "file_name": "d.jpg", "width": 800, "height": -600},
                    {"id": 5, "file_name": "e.jpg", "width": 800},
                    {"id": 6, "file_name": "f.jpg", "height": 600},
                ]
            ),
            existing_annotator="Sara2727",
        )
        errors = "\n".join(result["errors"])
        self.assertEqual(result["records_read"], 6)
        self.assertEqual(result["items"], [])
        self.assertEqual(result["records_rejected"], 6)
        self.assertEqual(result["annotations_read"], 6)
        self.assertEqual(result["annotations_imported"], 0)
        self.assertEqual(result["annotations_rejected"], 6)
        self.assertIn("width '800'", errors)
        self.assertIn("height True", errors)
        self.assertIn("width 0", errors)
        self.assertIn("height -600", errors)
        self.assertIn("width 800 has no height", errors)
        self.assertIn("height 600 has no width", errors)
        self.assertNotIn("without dimensions", "\n".join(result["warnings"]))

    def test_clean_pair_and_absent_dimensions_import(self) -> None:
        # Hand-calculated: 3 records read, 3 items, 0 rejected;
        # dimensions exactly (800, 600), (1024.5, 768.25),
        # (None, None); 3 annotations imported.
        result = parse_coco(
            coco(
                [
                    {"id": 1, "file_name": "a.jpg", "width": 800, "height": 600},
                    {
                        "id": 2,
                        "file_name": "b.jpg",
                        "width": 1024.5,
                        "height": 768.25,
                    },
                    {"id": 3, "file_name": "c.jpg"},
                ]
            ),
            existing_annotator="Sara2727",
        )
        self.assertEqual(result["records_read"], 3)
        self.assertEqual(result["records_rejected"], 0)
        self.assertEqual(result["annotations_imported"], 3)
        self.assertEqual(result["annotations_rejected"], 0)
        self.assertEqual(
            [(item["width"], item["height"]) for item in result["items"]],
            [(800, 600), (1024.5, 768.25), (None, None)],
        )


if __name__ == "__main__":
    unittest.main()
