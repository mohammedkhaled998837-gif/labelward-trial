"""COCO image file names are read as written in the file.

The chosen file name (``file_name``, or the ``coco_url`` /
``flickr_url`` fallback) becomes the task's image. A name carrying
a control character used to be stored invisibly, and a spaces-only
name was stored as a blank image nobody can open. Each such image
record is rejected naming its record number (and the U+XXXX code),
while clean, Arabic, and space/tab-padded names import as before,
stored exactly as written.
"""

import json
import unittest

from labelward.importers import parse_coco


def coco(images: list[dict[str, object]]) -> str:
    return json.dumps(
        {
            "images": images,
            "annotations": [],
            "categories": [{"id": 1, "name": "cat"}],
        }
    )


class CocoFileNameTypedTest(unittest.TestCase):
    def test_control_and_blank_file_names_rejected_by_record(self) -> None:
        # Hand-calculated: records 1 (VT + cat.jpg), 2 (spaces
        # only), and 3 (cat + SOH + .jpg) are rejected; record 4
        # dog.jpg stands. Read 4, items 1, rejected 3.
        result = parse_coco(
            coco(
                [
                    {"id": 1, "file_name": "\x0bcat.jpg"},
                    {"id": 2, "file_name": "   "},
                    {"id": 3, "file_name": "cat\x01.jpg"},
                    {"id": 4, "file_name": "dog.jpg"},
                ]
            )
        )
        errors = "\n".join(result["errors"])
        self.assertIn("image record 1", errors)
        self.assertIn("U+000B", errors)
        self.assertIn("image record 2", errors)
        self.assertIn("blank", errors)
        self.assertIn("image record 3", errors)
        self.assertIn("U+0001", errors)
        self.assertEqual(result["records_read"], 4)
        self.assertEqual(result["records_rejected"], 3)
        self.assertEqual(len(result["items"]), 1)
        self.assertEqual(result["items"][0]["image"], "dog.jpg")

    def test_clean_padded_and_arabic_file_names_import_as_written(
        self,
    ) -> None:
        # Hand-calculated: both records import, names stored
        # exactly as written, padding included.
        result = parse_coco(
            coco(
                [
                    {"id": 1, "file_name": " cat.jpg\t"},
                    {"id": 2, "coco_url": "شارع.jpg"},
                ]
            )
        )
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["records_rejected"], 0)
        self.assertEqual(
            [item["image"] for item in result["items"]],
            [" cat.jpg\t", "شارع.jpg"],
        )


if __name__ == "__main__":
    unittest.main()
