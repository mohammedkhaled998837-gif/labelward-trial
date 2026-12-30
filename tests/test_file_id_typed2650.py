import json
import unittest

from labelward.importers import parse_coco, parse_label_studio

LABELS = ["positive", "negative", "neutral"]
NAMES = {"11": "سارة", "12": "عمر"}


def ls_record(task_id: object, text: str) -> dict[str, object]:
    return {
        "id": task_id,
        "data": {"text": text},
        "annotations": [
            {
                "completed_by": 11,
                "result": [{"type": "choices", "value": {"choices": ["positive"]}}],
            }
        ],
    }


class LabelStudioIdTypedTest(unittest.TestCase):
    def test_control_id_refused_named_clean_ids_import(self) -> None:
        # Worked example: 5 records read; clean T1, numeric 4 and
        # padded Arabic id import (3); VT+T2 and T3+SOH are rejected
        # naming record + U+XXXX (2). No invisible id is stored.
        content = json.dumps(
            [
                ls_record("T1", "one"),
                ls_record("\x0bT2", "two"),
                ls_record("T3\x01", "three"),
                ls_record(4, "four"),
                ls_record(" مهمة-5 ", "five"),
            ]
        )
        result = parse_label_studio(content, LABELS, annotator_map=NAMES)
        self.assertEqual(result["records_read"], 5)
        self.assertEqual(result["records_rejected"], 2)
        self.assertEqual(
            [item["external_id"] for item in result["items"]],
            ["T1", "4", "مهمة-5"],
        )
        errors = " ".join(result["errors"])
        self.assertIn("record 2", errors)
        self.assertIn("U+000B", errors)
        self.assertIn("record 3", errors)
        self.assertIn("U+0001", errors)
        for item in result["items"]:
            self.assertNotIn("\x0b", str(item["external_id"]))
            self.assertNotIn("\x01", str(item["external_id"]))

    def test_tab_inside_and_padded_id_import(self) -> None:
        content = json.dumps([ls_record("T\t6", "six"), ls_record("\t T7 \t", "seven")])
        result = parse_label_studio(content, LABELS, annotator_map=NAMES)
        self.assertEqual(result["errors"], [])
        self.assertEqual(
            [item["external_id"] for item in result["items"]], ["T 6", "T7"]
        )


class CocoIdTypedTest(unittest.TestCase):
    def test_control_ids_refused_named_clean_box_imports(self) -> None:
        # Worked example: category ESC+2 rejected naming U+001B;
        # image FF+11 rejected naming U+000C; annotations read 3 =
        # imported 1 (image 10, category 1) + rejected 2 naming
        # U+001B (category_id) and U+000C (image_id).
        content = json.dumps(
            {
                "categories": [
                    {"id": 1, "name": "cat"},
                    {"id": "\x1b2", "name": "dog"},
                ],
                "images": [
                    {"id": 10, "file_name": "a.jpg", "width": 100, "height": 100},
                    {
                        "id": "\x0c11",
                        "file_name": "b.jpg",
                        "width": 100,
                        "height": 100,
                    },
                ],
                "annotations": [
                    {
                        "id": 100,
                        "image_id": 10,
                        "category_id": 1,
                        "bbox": [1, 2, 3, 4],
                    },
                    {
                        "id": 101,
                        "image_id": 10,
                        "category_id": "\x1b2",
                        "bbox": [1, 2, 3, 4],
                    },
                    {
                        "id": 102,
                        "image_id": "\x0c11",
                        "category_id": 1,
                        "bbox": [1, 2, 3, 4],
                    },
                ],
            }
        )
        result = parse_coco(content, existing_annotator="سارة")
        self.assertEqual(result["records_read"], 2)
        self.assertEqual(result["records_rejected"], 1)
        self.assertEqual([item["external_id"] for item in result["items"]], ["10"])
        self.assertEqual(result["annotations_read"], 3)
        self.assertEqual(result["annotations_imported"], 1)
        self.assertEqual(result["annotations_rejected"], 2)
        errors = " ".join(result["errors"])
        self.assertIn("category 2", errors)
        self.assertIn("U+001B", errors)
        self.assertIn("image record 2", errors)
        self.assertIn("U+000C", errors)


if __name__ == "__main__":
    unittest.main()
