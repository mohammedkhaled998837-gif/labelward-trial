"""Label entries arriving in a Label Studio file are read as written.

A choice carrying a control character must not import as the clean
label silently (identity canonicalisation splits on VT/FF/NEL), an
internal control character must be refused naming its U+XXXX code,
and a spaces-only label must never be stored as an empty label.
Clean, Arabic, look-alike, and space/tab-padded labels import as
before, under the label set's spelling.
"""

import json
import unittest

from labelward.importers import parse_label_studio

LABELS = ["positive", "negative", "needs review"]


def ann(choices: list[str], name: str = "Sara") -> dict[str, object]:
    return {
        "completed_by_name": name,
        "result": [{"type": "choices", "value": {"choices": choices}}],
    }


def task(task_id: int, annotations: list[dict[str, object]]) -> dict[str, object]:
    return {
        "id": task_id,
        "data": {"text": f"task {task_id}"},
        "annotations": annotations,
    }


class LabelChoiceTypedTest(unittest.TestCase):
    def test_control_or_blank_choices_rejected_by_record(self) -> None:
        content = json.dumps(
            [
                task(1, [ann(["\x0bpositive"]), ann(["negative"], "Omar")]),
                task(2, [ann(["negative\x01"])]),
                task(3, [ann(["   "]), ann(["positive"], "Omar")]),
            ]
        )
        result = parse_label_studio(content, LABELS)
        # Hand count: 5 label entries read; every record carries a
        # poisoned choice, so every record is rejected by name and
        # nothing imports — no clean label is silently substituted.
        self.assertEqual(result["annotations_read"], 5)
        self.assertEqual(result["annotations_imported"], 0)
        self.assertEqual(result["annotations_rejected"], 5)
        self.assertEqual(result["records_rejected"], 3)
        self.assertEqual(result["items"], [])
        errors = "\n".join(result["errors"])
        for needle in ("record 1", "U+000B", "record 2", "U+0001", "record 3", "blank"):
            self.assertIn(needle, errors)

    def test_blank_choice_never_stored_without_label_set(self) -> None:
        content = json.dumps([task(1, [ann(["  "])]), task(2, [ann(["\x85"])])])
        result = parse_label_studio(content, None)
        self.assertEqual(result["annotations_read"], 2)
        self.assertEqual(result["annotations_imported"], 0)
        self.assertEqual(result["annotations_rejected"], 2)
        self.assertEqual(result["items"], [])
        errors = "\n".join(result["errors"])
        self.assertIn("blank", errors)
        self.assertIn("U+0085", errors)

    def test_clean_lookalike_and_padded_choices_import(self) -> None:
        content = json.dumps(
            [
                task(
                    1,
                    [
                        ann(["positive"]),
                        ann([" negative\t"], "Omar"),
                        ann(["POSITIVE"], "Layla"),
                        ann(["needs\treview"], "Mona"),
                    ],
                )
            ]
        )
        result = parse_label_studio(content, LABELS)
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["annotations_imported"], 4)
        labels = [a["label"] for item in result["items"] for a in item["annotations"]]
        self.assertEqual(labels, ["positive", "negative", "positive", "needs review"])


if __name__ == "__main__":
    unittest.main()
