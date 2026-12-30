"""A one-sided original image dimension is refused by name.

Present original_width/original_height in a Label Studio file must
come as a pair: exactly one of them present (the other absent or
null) used to import a lone dimension that travelled into deliveries
as an image size nobody wrote. Both absent stays absent and a clean
pair imports as before.
"""

import json
import unittest

from labelward.importers import parse_label_studio

LABELS = ["cat", "dog"]


def task(
    task_id: int,
    width: object = "absent",
    height: object = "absent",
    name: str = "Sara",
) -> dict[str, object]:
    result: dict[str, object] = {
        "type": "rectanglelabels",
        "value": {
            "x": 10,
            "y": 20,
            "width": 30,
            "height": 40,
            "rectanglelabels": ["cat"],
        },
    }
    if width != "absent":
        result["original_width"] = width
    if height != "absent":
        result["original_height"] = height
    return {
        "id": task_id,
        "data": {"image": f"image-{task_id}.jpg"},
        "annotations": [{"completed_by_name": name, "result": [result]}],
    }


class LoneOriginalDimensionTest(unittest.TestCase):
    def test_one_sided_dimensions_rejected_by_record(self) -> None:
        content = json.dumps(
            [
                task(1, width=800),
                task(2, height=600),
                task(3, width=800, height=None),
                task(4, width=None, height=600),
            ]
        )
        result = parse_label_studio(content, LABELS, "detection")
        # Hand count: 4 records, 4 label entries; every record is
        # one-sided, so every record is rejected and nothing imports.
        self.assertEqual(result["records_read"], 4)
        self.assertEqual(result["records_rejected"], 4)
        self.assertEqual(result["annotations_read"], 4)
        self.assertEqual(result["annotations_imported"], 0)
        self.assertEqual(result["annotations_rejected"], 4)
        self.assertEqual(result["items"], [])
        errors = "\n".join(result["errors"])
        for needle in (
            "record 1",
            "original_height is missing beside original_width",
            "record 2",
            "original_width is missing beside original_height",
            "record 3",
            "record 4",
        ):
            self.assertIn(needle, errors)

    def test_absent_and_paired_dimensions_import(self) -> None:
        content = json.dumps([task(1), task(2, width=800, height=600, name="Omar")])
        result = parse_label_studio(content, LABELS, "detection")
        # Hand count: 2 records, both clean.
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["annotations_imported"], 2)
        dimensions = [(item["width"], item["height"]) for item in result["items"]]
        self.assertEqual(dimensions, [(None, None), (800, 600)])


if __name__ == "__main__":
    unittest.main()
