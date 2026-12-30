"""Span offsets arriving in a Label Studio file are read as written.

A `labels` result's start/end used to be stored unchecked: a string
"1_0", a boolean, a float, a negative offset, or end before start
imported silently and travelled into deliveries as a span nobody
wrote. Present offsets must be whole JSON numbers with
0 <= start <= end, refused by name otherwise; absent offsets stay
absent and clean offsets import as before.
"""

import json
import unittest

from labelward.importers import parse_label_studio

LABELS = ["positive", "negative"]


def ann(start: object, end: object, name: str = "Sara") -> dict[str, object]:
    value: dict[str, object] = {"labels": ["positive"], "text": "hello"}
    if start is not None:
        value["start"] = start
    if end is not None:
        value["end"] = end
    return {
        "completed_by_name": name,
        "result": [{"type": "labels", "value": value}],
    }


def task(task_id: int, annotations: list[dict[str, object]]) -> dict[str, object]:
    return {
        "id": task_id,
        "data": {"text": f"task {task_id} hello world"},
        "annotations": annotations,
    }


class SpanOffsetsTypedTest(unittest.TestCase):
    def test_poisoned_offsets_rejected_by_record(self) -> None:
        content = json.dumps(
            [
                task(1, [ann("1_0", 5)]),
                task(2, [ann(True, 5)]),
                task(3, [ann(1.5, 5)]),
                task(4, [ann(-1, 5)]),
                task(5, [ann(6, 5)]),
            ]
        )
        result = parse_label_studio(content, LABELS)
        # Hand count: 5 records, 5 label entries read; every record
        # carries a poisoned offset, so every record is rejected by
        # name and nothing imports.
        self.assertEqual(result["records_read"], 5)
        self.assertEqual(result["records_rejected"], 5)
        self.assertEqual(result["annotations_read"], 5)
        self.assertEqual(result["annotations_imported"], 0)
        self.assertEqual(result["annotations_rejected"], 5)
        self.assertEqual(result["items"], [])
        errors = "\n".join(result["errors"])
        for needle in (
            "record 1",
            "'1_0'",
            "record 2",
            "True",
            "record 3",
            "1.5",
            "record 4",
            "-1",
            "record 5",
            "end 5 is before start 6",
        ):
            self.assertIn(needle, errors)

    def test_clean_and_absent_offsets_import(self) -> None:
        content = json.dumps(
            [
                task(1, [ann(0, 5)]),
                task(2, [ann(5, 5, "Omar")]),
                task(3, [ann(None, None, "Layla")]),
            ]
        )
        result = parse_label_studio(content, LABELS)
        self.assertEqual(result["records_rejected"], 0)
        self.assertEqual(result["annotations_imported"], 3)
        extras = [item["annotations"][0]["extra"] for item in result["items"]]
        self.assertEqual((extras[0]["start"], extras[0]["end"]), (0, 5))
        self.assertEqual((extras[1]["start"], extras[1]["end"]), (5, 5))
        self.assertIsNone(extras[2]["start"])
        self.assertIsNone(extras[2]["end"])


if __name__ == "__main__":
    unittest.main()
