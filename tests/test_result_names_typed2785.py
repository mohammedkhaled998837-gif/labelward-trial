"""Result from_name/to_name arriving in a file are read as written.

The names are compared with the lead's chosen ``label_from_name``
and named in set-aside warnings. A control character around the
chosen name used to never match, so the label was set aside with
an invisible character in the warning; a number, boolean, list, or
blank name was set aside or silently ignored the same way. A
present name must be non-blank text without control characters
(except tab), refused by name otherwise; absent stays absent and
clean names behave exactly as before.
"""

import json
import unittest

from labelward.importers import parse_label_studio

LABELS = ["positive", "negative"]


def result(
    from_name: object = "sentiment", to_name: object = "text"
) -> dict[str, object]:
    entry: dict[str, object] = {
        "type": "choices",
        "value": {"choices": ["positive"]},
    }
    if from_name is not None:
        entry["from_name"] = from_name
    if to_name is not None:
        entry["to_name"] = to_name
    return entry


def task(
    task_id: int, results: list[dict[str, object]], name: str = "Sara"
) -> dict[str, object]:
    return {
        "id": task_id,
        "data": {"text": f"task {task_id} hello world"},
        "annotations": [{"completed_by_name": name, "result": results}],
    }


class ResultNamesTypedTest(unittest.TestCase):
    def test_poisoned_names_rejected_by_record(self) -> None:
        content = json.dumps(
            [
                task(1, [result("\x0bsentiment")]),
                task(2, [result("sentiment", "te\x0cxt")]),
                task(3, [result(42)]),
                task(4, [result("sentiment", True)]),
                task(5, [result("   ")]),
                task(6, [result("sentiment", ["text"])]),
            ]
        )
        parsed = parse_label_studio(content, LABELS, label_from_name="sentiment")
        # Hand count: 6 records, 6 label entries read; every record
        # carries a poisoned name, so every record is rejected by
        # name and nothing imports or is set aside unnamed.
        self.assertEqual(parsed["records_read"], 6)
        self.assertEqual(parsed["records_rejected"], 6)
        self.assertEqual(parsed["annotations_read"], 6)
        self.assertEqual(parsed["annotations_imported"], 0)
        self.assertEqual(parsed["annotations_rejected"], 6)
        self.assertEqual(parsed["items"], [])
        errors = "\n".join(parsed["errors"])
        for needle in (
            "record 1",
            "from_name",
            "U+000B",
            "record 2",
            "to_name",
            "U+000C",
            "record 3",
            "from_name 42",
            "record 4",
            "to_name True",
            "record 5",
            "blank",
            "record 6",
            "['text']",
        ):
            self.assertIn(needle, errors)

    def test_clean_names_behave_as_before(self) -> None:
        content = json.dumps(
            [
                task(1, [result()]),
                task(2, [result("مشاعر"), result()], "Omar"),
            ]
        )
        parsed = parse_label_studio(content, LABELS, label_from_name="sentiment")
        # Hand count: task 1 imports its label; task 2's clean
        # Arabic-named result is set aside with a warning as before
        # and its sentiment result imports. 2 items, 2 labels.
        self.assertEqual(parsed["records_read"], 2)
        self.assertEqual(parsed["records_rejected"], 0)
        self.assertEqual(parsed["annotations_imported"], 2)
        self.assertEqual(len(parsed["items"]), 2)
        self.assertTrue(any("مشاعر" in warning for warning in parsed["warnings"]))

        unchosen = parse_label_studio(
            json.dumps(
                [
                    task(3, [result(" sentiment\t", "\ttext ")]),
                    task(4, [result(None, None)], "Layla"),
                ]
            ),
            LABELS,
        )
        # Hand count: with no chosen name, padded clean names and
        # absent names import exactly as before: 2 items, 2 labels.
        self.assertEqual(unchosen["records_rejected"], 0)
        self.assertEqual(unchosen["annotations_imported"], 2)
        self.assertEqual(len(unchosen["items"]), 2)


if __name__ == "__main__":
    unittest.main()
