"""Rectangle dimensions/rotation in a Label Studio file, read as written.

A `rectanglelabels` result's `original_width`/`original_height` and
its `value.rotation` used to be stored unchecked: a string "800", a
boolean, zero, or a negative dimension became the item's width/height
and travelled into deliveries, and a string or boolean rotation was
stored as a span of degrees nobody wrote. Present values must be
finite JSON numbers (dimensions above 0), refused by name otherwise;
absent values stay absent and clean values import as before.
"""

import json
import unittest

from labelward.importers import parse_label_studio

LABELS = ["cat", "dog"]


def task(
    task_id: int,
    width: object = None,
    height: object = None,
    rotation: object = None,
    name: str = "Sara",
) -> dict[str, object]:
    value: dict[str, object] = {
        "x": 10,
        "y": 20,
        "width": 30,
        "height": 40,
        "rectanglelabels": ["cat"],
    }
    if rotation is not None:
        value["rotation"] = rotation
    result: dict[str, object] = {"type": "rectanglelabels", "value": value}
    if width is not None:
        result["original_width"] = width
    if height is not None:
        result["original_height"] = height
    return {
        "id": task_id,
        "data": {"image": f"img{task_id}.jpg"},
        "annotations": [{"completed_by_name": name, "result": [result]}],
    }


class RectangleDimensionsTypedTest(unittest.TestCase):
    def test_poisoned_dimensions_and_rotation_rejected_by_record(self) -> None:
        content = json.dumps(
            [
                task(1, width="800", height=600),
                task(2, width=800, height=True),
                task(3, width=0, height=600),
                task(4, width=800, height=-5),
                task(5, width=800, height=600, rotation="45"),
                task(6, width=800, height=600, rotation=True),
            ]
        )
        result = parse_label_studio(content, LABELS, "detection")
        # Hand count: 6 records, 6 label entries read; every record
        # carries a poisoned dimension or rotation, so every record
        # is rejected by name and nothing imports.
        self.assertEqual(result["records_read"], 6)
        self.assertEqual(result["records_rejected"], 6)
        self.assertEqual(result["annotations_read"], 6)
        self.assertEqual(result["annotations_imported"], 0)
        self.assertEqual(result["annotations_rejected"], 6)
        self.assertEqual(result["items"], [])
        errors = "\n".join(result["errors"])
        for needle in (
            "record 1",
            "original_width '800'",
            "record 2",
            "original_height True",
            "record 3",
            "original_width 0",
            "record 4",
            "original_height -5",
            "record 5",
            "rotation '45'",
            "record 6",
            "rotation True",
        ):
            self.assertIn(needle, errors)

    def test_clean_and_absent_dimensions_import(self) -> None:
        content = json.dumps(
            [
                task(1, width=800, height=600, rotation=0),
                task(2, width=1024.5, height=768.25, rotation=-12.5, name="Omar"),
                task(3, name="Layla"),
            ]
        )
        result = parse_label_studio(content, LABELS, "detection")
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["records_rejected"], 0)
        self.assertEqual(result["annotations_imported"], 3)
        sizes = [(item["width"], item["height"]) for item in result["items"]]
        self.assertEqual(sizes, [(800, 600), (1024.5, 768.25), (None, None)])
        rotations = [
            item["annotations"][0]["extra"]["rotation"] for item in result["items"]
        ]
        self.assertEqual(rotations, [0, -12.5, None])


if __name__ == "__main__":
    unittest.main()
