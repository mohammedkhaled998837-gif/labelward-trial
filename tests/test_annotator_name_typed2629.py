"""Annotator names arriving in an import file are read as written.

A completed_by_name (or the lead's annotator-map name) carrying a
control character, or only spaces, must not become a second,
invisible labeler beside the clean name: the annotation is
rejected naming its record and the U+XXXX code. Clean, Arabic,
and space/tab-padded names import as the clean name.
"""

import json
import unittest

from labelward.importers import parse_label_studio

LABELS = ["positive", "negative"]


def ann(label: str, **who: object) -> dict[str, object]:
    return {
        **who,
        "result": [{"type": "choices", "value": {"choices": [label]}}],
    }


def task(task_id: int, annotations: list[dict[str, object]]) -> dict[str, object]:
    return {
        "id": task_id,
        "data": {"text": f"task {task_id}"},
        "annotations": annotations,
    }


class AnnotatorNameTypedTest(unittest.TestCase):
    def test_control_or_blank_names_rejected_by_record(self) -> None:
        content = json.dumps(
            [
                task(
                    1,
                    [
                        ann("positive", completed_by_name="\x0bSara"),
                        ann("positive", completed_by=12),
                    ],
                ),
                task(2, [ann("negative", completed_by_name="Sara\x01")]),
                task(
                    3,
                    [
                        ann("positive", completed_by_name="   "),
                        ann("negative", completed_by=11),
                    ],
                ),
            ]
        )
        result = parse_label_studio(
            content,
            LABELS,
            annotator_map={"11": "\x0cسارة", "12": "Omar"},
        )
        # Hand count: 5 label entries read; every record carries a
        # poisoned name, so every record is rejected by name (the
        # import rule for any record error) and nothing imports —
        # no second, invisible labeler is created.
        self.assertEqual(result["annotations_read"], 5)
        self.assertEqual(result["annotations_imported"], 0)
        self.assertEqual(result["annotations_rejected"], 5)
        self.assertEqual(result["records_rejected"], 3)
        self.assertEqual(result["items"], [])
        errors = "\n".join(result["errors"])
        for needle in (
            "record 1",
            "U+000B",
            "record 2",
            "U+0001",
            "record 3",
            "blank",
            "U+000C",
        ):
            self.assertIn(needle, errors)

    def test_clean_arabic_and_padded_names_import(self) -> None:
        content = json.dumps(
            [
                task(
                    1,
                    [
                        ann("positive", completed_by_name=" Sara\t"),
                        ann("positive", completed_by=11),
                    ],
                )
            ]
        )
        result = parse_label_studio(content, LABELS, annotator_map={"11": "سارة"})
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["annotations_imported"], 2)
        annotators = [
            a["annotator"] for item in result["items"] for a in item["annotations"]
        ]
        self.assertEqual(annotators, ["Sara", "سارة"])


if __name__ == "__main__":
    unittest.main()
