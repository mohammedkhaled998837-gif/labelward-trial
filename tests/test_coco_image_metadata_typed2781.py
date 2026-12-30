"""COCO image metadata is read as written.

Every image field besides id/file_name/width/height is copied
into the item metadata exactly as written and travels into
deliveries. A control character in a metadata field name or in
a string value (top-level or nested) used to be stored
invisibly. It now rejects the image record naming the field
and its U+XXXX code; clean values import exactly.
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


class CocoImageMetadataTypedTest(unittest.TestCase):
    def test_poisoned_metadata_rejected_named(self) -> None:
        # Hand-calculated: 5 records read, 0 items, 5 rejected;
        # 5 annotations read, 0 imported, 5 rejected as matching
        # no imported image; each error names field + code.
        result = parse_coco(
            coco(
                [
                    {"id": 1, "file_name": "a.jpg", "note": "x\x0by"},
                    {"id": 2, "file_name": "b.jpg", "no\x0cte": "x"},
                    {"id": 3, "file_name": "c.jpg", "tags": ["ok", "x\x01y"]},
                    {"id": 4, "file_name": "d.jpg", "origin": {"city": "x\x85y"}},
                    {
                        "id": 5,
                        "file_name": "e.jpg",
                        "coco_url": "http://x/\x7fe.jpg",
                    },
                ]
            ),
            existing_annotator="Sara2781",
        )
        errors = "\n".join(result["errors"])
        self.assertEqual(result["records_read"], 5)
        self.assertEqual(result["items"], [])
        self.assertEqual(result["records_rejected"], 5)
        self.assertEqual(result["annotations_read"], 5)
        self.assertEqual(result["annotations_imported"], 0)
        self.assertEqual(result["annotations_rejected"], 5)
        self.assertIn("note", errors)
        self.assertIn("U+000B", errors)
        self.assertIn("U+000C", errors)
        self.assertIn("tags", errors)
        self.assertIn("U+0001", errors)
        self.assertIn("origin", errors)
        self.assertIn("U+0085", errors)
        self.assertIn("coco_url", errors)
        self.assertIn("U+007F", errors)

    def test_clean_metadata_imports_exact(self) -> None:
        # Hand-calculated: 4 records read, 4 items, 0 rejected;
        # metadata exactly as written; 4 annotations imported.
        result = parse_coco(
            coco(
                [
                    {"id": 1, "file_name": "a.jpg", "note": " \tpadded\t "},
                    {"id": 2, "file_name": "b.jpg", "note": "ملحوظة"},
                    {"id": 3, "file_name": "c.jpg", "note": "", "memo": "a\nb\r\nc"},
                    {
                        "id": 4,
                        "file_name": "d.jpg",
                        "score": 3,
                        "flag": True,
                        "tags": ["x", {"city": "القاهرة"}],
                    },
                ]
            ),
            existing_annotator="Sara2781",
        )
        self.assertEqual(result["records_read"], 4)
        self.assertEqual(result["records_rejected"], 0)
        self.assertEqual(result["annotations_imported"], 4)
        metadata = [item["metadata"] for item in result["items"]]
        self.assertEqual(
            metadata,
            [
                {"note": " \tpadded\t "},
                {"note": "ملحوظة"},
                {"note": "", "memo": "a\nb\r\nc"},
                {"score": 3, "flag": True, "tags": ["x", {"city": "القاهرة"}]},
            ],
        )


if __name__ == "__main__":
    unittest.main()
