"""Source annotation/result ids in the file are read as written.

A Label Studio annotation id or result id carrying a control
character, or written as a blank, boolean, float, or list, must
not be stored in the annotation extra as an identity nobody
wrote: the record is rejected naming the annotation, the field,
and the value or U+XXXX code. Absent ids stay absent; clean
numeric, Arabic, and space/tab-padded ids import exact.
"""

import json
import unittest

from labelward.importers import parse_label_studio

LABELS = ["positive", "negative"]


def task(
    task_id: int, ann_id: object, result_id: object, *, omit_result: bool = False
) -> dict[str, object]:
    result: dict[str, object] = {
        "type": "choices",
        "value": {"choices": ["positive"]},
    }
    if not omit_result:
        result["id"] = result_id
    return {
        "id": task_id,
        "data": {"text": f"task {task_id}"},
        "annotations": [
            {"id": ann_id, "completed_by_name": "Sara", "result": [result]}
        ],
    }


class SourceIdsTypedTest(unittest.TestCase):
    def test_poisoned_source_ids_rejected_by_name(self) -> None:
        content = json.dumps(
            [
                task(1, "\x0bA1", "r1"),
                task(2, 1002, True),
                task(3, 1.5, "r3"),
                task(4, 1004, "  "),
                task(5, ["x"], "r5"),
            ]
        )
        result = parse_label_studio(content, LABELS)
        # Hand count: 5 label entries read, every record poisoned,
        # so 0 imported and 5 rejected, nothing stored.
        self.assertEqual(result["annotations_read"], 5)
        self.assertEqual(result["annotations_imported"], 0)
        self.assertEqual(result["annotations_rejected"], 5)
        self.assertEqual(result["records_rejected"], 5)
        self.assertEqual(result["items"], [])
        errors = "\n".join(result["errors"])
        for needle in (
            "annotation id",
            "U+000B",
            "result id",
            "True",
            "1.5",
            "blank",
            "['x']",
        ):
            self.assertIn(needle, errors)

    def test_clean_and_absent_source_ids_import_exact(self) -> None:
        content = json.dumps(
            [
                task(1, 1001, "r-1"),
                task(2, " مهمة\t", None, omit_result=True),
            ]
        )
        result = parse_label_studio(content, LABELS)
        self.assertEqual(result["annotations_read"], 2)
        self.assertEqual(result["annotations_imported"], 2)
        self.assertEqual(result["annotations_rejected"], 0)
        extras = [item["annotations"][0]["extra"] for item in result["items"]]
        self.assertEqual(extras[0]["source_annotation_id"], 1001)
        self.assertEqual(extras[0]["source_result_id"], "r-1")
        self.assertEqual(extras[1]["source_annotation_id"], " مهمة\t")
        self.assertIsNone(extras[1]["source_result_id"])


if __name__ == "__main__":
    unittest.main()
