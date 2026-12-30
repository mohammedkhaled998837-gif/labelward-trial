"""Result source arriving in a Label Studio file is read as written.

A result's ``source`` value is stored in the annotation extra and
carried into delivery. It used to be stored unchecked, so a number,
a boolean, or a list travelled as the source nobody wrote, and a
control character inside it was stored invisibly. A present source
must be non-blank text without control characters (except tab),
refused by name otherwise; absent stays absent and clean text
imports exactly as written.
"""

import json
import unittest

from labelward.importers import parse_label_studio

LABELS = ["positive", "negative"]


def ann(source: object, name: str = "Sara") -> dict[str, object]:
    result: dict[str, object] = {
        "type": "choices",
        "value": {"choices": ["positive"]},
    }
    if source is not None:
        result["source"] = source
    return {"completed_by_name": name, "result": [result]}


def task(task_id: int, annotations: list[dict[str, object]]) -> dict[str, object]:
    return {
        "id": task_id,
        "data": {"text": f"task {task_id} hello world"},
        "annotations": annotations,
    }


class ResultSourceTypedTest(unittest.TestCase):
    def test_poisoned_sources_rejected_by_record(self) -> None:
        content = json.dumps(
            [
                task(1, [ann(42)]),
                task(2, [ann(True)]),
                task(3, [ann(["manual"])]),
                task(4, [ann("   ")]),
                task(5, [ann("man\x0bual")]),
            ]
        )
        result = parse_label_studio(content, LABELS)
        # Hand count: 5 records, 5 label entries read; every record
        # carries a poisoned source, so every record is rejected by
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
            "source 42",
            "record 2",
            "source True",
            "record 3",
            "['manual']",
            "record 4",
            "blank",
            "record 5",
            "U+000B",
        ):
            self.assertIn(needle, errors)

    def test_clean_and_absent_sources_import_exactly(self) -> None:
        content = json.dumps(
            [
                task(1, [ann("manual")]),
                task(2, [ann(" يدوي\t", "Omar")]),
                task(3, [ann(None, "Layla")]),
            ]
        )
        result = parse_label_studio(content, LABELS)
        # Hand count: 3 records, 3 imported, 0 rejected; the stored
        # source is exactly as written, absent stays None.
        self.assertEqual(result["records_read"], 3)
        self.assertEqual(result["records_rejected"], 0)
        self.assertEqual(result["annotations_imported"], 3)
        sources = [
            item["annotations"][0]["extra"]["source"] for item in result["items"]
        ]
        self.assertEqual(sources, ["manual", " يدوي\t", None])
