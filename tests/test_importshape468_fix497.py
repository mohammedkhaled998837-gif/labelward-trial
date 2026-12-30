"""Import shape guards: nothing silently dropped.

1. Duplicate CSV header (id,id) silently let the second column win:
   item A497/B497 imported as B497, unnamed. A repeated header name
   (also after stripping spaces, or differing only by case) must be
   refused naming the column, with nothing imported.
2. Label Studio was_cancelled as the string "false" was counted as
   cancelled and the label was lost. was_cancelled must be the JSON
   boolean true/false; anything else rejects the record naming the
   field and value, and the annotation counts as rejected, never
   cancelled. A real false keeps the label; a real true cancels.
3. Duplicate keys in a JSON object silently let the last value win
   (same silent-loss shape as the duplicate header), in both Label
   Studio and COCO files: refused naming the key, 0 imported.
4. A NUL character in Label Studio text was stored silently (CSV
   already warns); it must warn by record, stored exactly as
   written. Label Studio text past the deliberate field limit that
   CSV already names (CSV_FIELD_LIMIT) is rejected naming the field,
   its length, and the limit, instead of being stored whole.
"""

import json
import unittest
from unittest import mock

from labelward import importers
from labelward.importers import parse_coco, parse_csv, parse_label_studio

LABELS = ["up497", "down497"]
MAP = {"4971": "Nour497"}


def ls_task(was_cancelled_marker: object, text: str = "one497") -> str:
    ann: dict[str, object] = {
        "id": 1,
        "completed_by": 4971,
        "result": [
            {
                "from_name": "state",
                "type": "choices",
                "value": {"choices": ["up497"]},
            }
        ],
    }
    if was_cancelled_marker is not ...:
        ann["was_cancelled"] = was_cancelled_marker
    return json.dumps(
        [
            {
                "id": 49701,
                "data": {"text": text},
                "annotations": [ann],
            }
        ]
    )


class DuplicateHeaderTest(unittest.TestCase):
    def test_duplicate_id_header_refused_nothing_imported(self) -> None:
        result = parse_csv(
            "id,id,text,label,annotator\nA497,B497,one497,up497,Nour497\n", LABELS
        )
        self.assertEqual(result["items"], [])
        self.assertTrue(
            any(
                "duplicate" in e and "'id'" in e and "nothing was imported" in e
                for e in result["errors"]
            ),
            result["errors"],
        )

    def test_duplicate_header_after_strip_and_case_refused(self) -> None:
        for header in ("id, id ,text", "id,ID,text", "id,text,text"):
            result = parse_csv(header + "\nA497,B497,one497\n", LABELS)
            self.assertEqual(result["items"], [], header)
            self.assertTrue(
                any("duplicate" in e for e in result["errors"]),
                (header, result["errors"]),
            )

    def test_distinct_header_still_imports(self) -> None:
        result = parse_csv(
            "id,text,label,annotator\nA497,one497,up497,Nour497\n", LABELS
        )
        self.assertEqual(result["errors"], [])
        self.assertEqual([i["external_id"] for i in result["items"]], ["A497"])


class WasCancelledTest(unittest.TestCase):
    def test_string_false_rejected_named_not_cancelled(self) -> None:
        result = parse_label_studio(ls_task("false"), LABELS, annotator_map=MAP)
        self.assertEqual(result["items"], [])
        self.assertEqual(result["annotations_cancelled"], 0)
        self.assertEqual(result["annotations_rejected"], 1)
        self.assertTrue(
            any("was_cancelled" in e and "'false'" in e for e in result["errors"]),
            result["errors"],
        )

    def test_string_true_and_number_rejected_named(self) -> None:
        for value in ("true", 1, 0, None):
            result = parse_label_studio(ls_task(value), LABELS, annotator_map=MAP)
            self.assertEqual(result["items"], [], value)
            self.assertEqual(result["annotations_cancelled"], 0, value)
            self.assertTrue(
                any("was_cancelled" in e for e in result["errors"]),
                (value, result["errors"]),
            )

    def test_real_false_keeps_label_real_true_cancels(self) -> None:
        kept = parse_label_studio(ls_task(False), LABELS, annotator_map=MAP)
        self.assertEqual(kept["errors"], [])
        self.assertEqual(kept["annotations_imported"], 1)
        self.assertEqual(kept["items"][0]["annotations"][0]["label"], "up497")
        cancelled = parse_label_studio(ls_task(True), LABELS, annotator_map=MAP)
        self.assertEqual(cancelled["annotations_cancelled"], 1)
        self.assertEqual(cancelled["annotations_imported"], 0)
        absent = parse_label_studio(ls_task(...), LABELS, annotator_map=MAP)
        self.assertEqual(absent["annotations_imported"], 1)


class DuplicateJsonKeyTest(unittest.TestCase):
    def test_label_studio_duplicate_key_refused(self) -> None:
        content = (
            '[{"id": 49702, "data": {"text": "first497",'
            ' "text": "second497"}, "annotations": []}]'
        )
        result = parse_label_studio(content, LABELS, annotator_map=MAP)
        self.assertEqual(result["items"], [])
        self.assertTrue(
            any(
                "duplicate key" in e and "'text'" in e and "nothing was imported" in e
                for e in result["errors"]
            ),
            result["errors"],
        )

    def test_coco_duplicate_key_refused(self) -> None:
        content = (
            '{"images": [{"id": 1, "id": 2, "file_name": "a497.png"}],'
            ' "annotations": [], "categories": []}'
        )
        result = parse_coco(content)
        self.assertEqual(result["items"], [])
        self.assertTrue(
            any("duplicate key" in e and "'id'" in e for e in result["errors"]),
            result["errors"],
        )


class LabelStudioTextShapeTest(unittest.TestCase):
    def test_nul_in_text_warned_not_silent(self) -> None:
        result = parse_label_studio(
            ls_task(False, text="one\x00two497"), LABELS, annotator_map=MAP
        )
        self.assertEqual(len(result["items"]), 1)
        self.assertEqual(result["items"][0]["text"], "one\x00two497")
        self.assertTrue(any("NUL" in w for w in result["warnings"]), result["warnings"])

    def test_text_over_field_limit_rejected_named(self) -> None:
        with mock.patch.object(importers, "MAX_FIELD_CHARS", 10):
            result = parse_label_studio(
                ls_task(False, text="x" * 11), LABELS, annotator_map=MAP
            )
        self.assertEqual(result["items"], [])
        self.assertTrue(
            any("text" in e and "11" in e and "10" in e for e in result["errors"]),
            result["errors"],
        )
        # The real limit is the deliberate one CSV already names.
        self.assertEqual(importers.MAX_FIELD_CHARS, importers.CSV_FIELD_LIMIT)


if __name__ == "__main__":
    unittest.main()
