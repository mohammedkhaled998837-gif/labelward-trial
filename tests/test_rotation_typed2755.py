"""Rotation on choices/labels results in a Label Studio file.

Every result's ``value.rotation`` is copied into the annotation
extra whatever the result type, but the rotation guard used to run
only for ``rectanglelabels``. A choices or labels result carrying a
string, boolean, or list rotation imported silently and travelled
into deliveries as degrees nobody wrote. A present rotation must
be a finite JSON number for every result type, refused by name
otherwise; absent stays absent and clean values import exactly.
"""

import json
import unittest

from labelward.importers import parse_label_studio

LABELS = ["cat", "dog"]


def choices_task(task_id: int, rotation: object = None) -> dict[str, object]:
    value: dict[str, object] = {"choices": ["cat"]}
    if rotation is not None:
        value["rotation"] = rotation
    return {
        "id": task_id,
        "data": {"text": f"task {task_id}"},
        "annotations": [
            {
                "completed_by_name": "Sara",
                "result": [{"type": "choices", "value": value}],
            }
        ],
    }


def labels_task(task_id: int, rotation: object = None) -> dict[str, object]:
    value: dict[str, object] = {
        "start": 0,
        "end": 3,
        "text": "cat",
        "labels": ["cat"],
    }
    if rotation is not None:
        value["rotation"] = rotation
    return {
        "id": task_id,
        "data": {"text": "cat sat"},
        "annotations": [
            {
                "completed_by_name": "Omar",
                "result": [{"type": "labels", "value": value}],
            }
        ],
    }


class RotationTypedTest(unittest.TestCase):
    def test_poisoned_rotation_on_choices_and_labels_rejected(self) -> None:
        content = json.dumps(
            [
                choices_task(1, rotation="45"),
                choices_task(2, rotation=True),
                labels_task(3, rotation=[45]),
                labels_task(4, rotation="x"),
            ]
        )
        result = parse_label_studio(content, LABELS, "classification")
        # Hand count: 4 records, one label entry each; every record
        # carries a poisoned rotation, so all 4 are rejected by name
        # and nothing imports.
        self.assertEqual(result["records_read"], 4)
        self.assertEqual(result["records_rejected"], 4)
        self.assertEqual(result["annotations_read"], 4)
        self.assertEqual(result["annotations_imported"], 0)
        self.assertEqual(result["annotations_rejected"], 4)
        self.assertEqual(result["items"], [])
        errors = "\n".join(result["errors"])
        for needle in (
            "rotation '45'",
            "rotation True",
            "rotation [45]",
            "rotation 'x'",
        ):
            self.assertIn(needle, errors)

    def test_clean_and_absent_rotation_import_exactly(self) -> None:
        content = json.dumps(
            [
                choices_task(1, rotation=0),
                labels_task(2, rotation=-12.5),
                choices_task(3),
            ]
        )
        result = parse_label_studio(content, LABELS, "classification")
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["records_rejected"], 0)
        self.assertEqual(result["annotations_imported"], 3)
        rotations = [
            item["annotations"][0]["extra"]["rotation"] for item in result["items"]
        ]
        self.assertEqual(rotations, [0, -12.5, None])


if __name__ == "__main__":
    unittest.main()
