"""Span text arriving in a Label Studio file is read as written.

A `labels` result's value.text is stored as span_text and carried
into delivery. It used to be stored unchecked: a number, boolean,
or list was stored as-is, and a control character inside it was
stored invisibly. A present span text must be text without control
characters (tab/CR/LF excepted: span text quotes task text, where
newlines are legitimate), refused by name otherwise; absent text
stays absent and clean text imports exactly as written.
"""

import json
import unittest

from labelward.importers import parse_label_studio

LABELS = ["positive", "negative"]


def ann(text: object, name: str = "Sara") -> dict[str, object]:
    value: dict[str, object] = {"labels": ["positive"], "start": 0, "end": 5}
    if text is not None:
        value["text"] = text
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


class SpanTextTypedTest(unittest.TestCase):
    def test_poisoned_span_text_rejected_by_record(self) -> None:
        content = json.dumps(
            [
                task(1, [ann(42)]),
                task(2, [ann(True)]),
                task(3, [ann(["x"])]),
                task(4, [ann("a\x01b")]),
                task(5, [ann("\x0bword")]),
            ]
        )
        result = parse_label_studio(content, LABELS)
        # Hand count: 5 records, 5 label entries read; every record
        # carries a poisoned span text, so every record is rejected
        # by name and nothing imports.
        self.assertEqual(result["records_read"], 5)
        self.assertEqual(result["records_rejected"], 5)
        self.assertEqual(result["annotations_read"], 5)
        self.assertEqual(result["annotations_imported"], 0)
        self.assertEqual(result["annotations_rejected"], 5)
        self.assertEqual(result["items"], [])
        errors = "\n".join(result["errors"])
        for needle in (
            "record 1",
            "span text 42",
            "record 2",
            "span text True",
            "record 3",
            "span text ['x']",
            "record 4",
            "U+0001",
            "record 5",
            "U+000B",
        ):
            self.assertIn(needle, errors)

    def test_clean_and_absent_span_text_import_exact(self) -> None:
        content = json.dumps(
            [
                task(1, [ann("مرحبا بالعالم")]),
                task(2, [ann("line one\tindented\nline two", "Omar")]),
                task(3, [ann(None, "Layla")]),
            ]
        )
        result = parse_label_studio(content, LABELS)
        self.assertEqual(result["records_rejected"], 0)
        self.assertEqual(result["annotations_imported"], 3)
        extras = [item["annotations"][0]["extra"] for item in result["items"]]
        self.assertEqual(extras[0]["span_text"], "مرحبا بالعالم")
        self.assertEqual(extras[1]["span_text"], "line one\tindented\nline two")
        self.assertIsNone(extras[2]["span_text"])


if __name__ == "__main__":
    unittest.main()
