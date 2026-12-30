"""Typed import field/column names (user day step 1: import).

Worked example: the clean fixture imports 12 tasks as 1 batch.
A field/column name typed with a control character must refuse
naming the field and its U+XXXX code, importing 0 — never stripped
to the clean name, stored invisibly, or read as blank so a default
or "no check" silently replaces it. Space/tab padding around the
typed names still imports 12.
"""

import pathlib
import unittest
import urllib.parse

from tests.http_helper import HttpDay

FIXTURES = pathlib.Path(__file__).resolve().parent.parent / "fixtures"

CLEAN: dict[str, str] = {
    "batch_name": "typed-field-names",
    "format": "label_studio",
    "task_type": "classification",
    "label_set": "positive\nnegative\nneutral",
    "encoding": "utf-8",
    "text_field": "text",
    "image_field": "image",
    "label_from_name": "sentiment",
    "date_field": "received_date",
    "annotator_map": "11=سارة (Sara)\n12=عمر (Omar)",
    "date_order": "unambiguous",
    "delimiter": "auto",
    "box_coord": "",
}


class ImportFieldNamesTypedTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.raw = (FIXTURES / "clean/label-studio-export.json").read_bytes()

    def tearDown(self) -> None:
        self.day.close()

    def import_with(self, **overrides: str) -> tuple[int, str, str | None]:
        fields = dict(CLEAN)
        fields.update(overrides)
        result: tuple[int, str, str | None] = self.day.post_multipart(
            "/import", fields, "batch_file", "label-studio-export.json", self.raw
        )
        return result

    def test_poisoned_field_names_refused_named_nothing_imported(self) -> None:
        cases = [
            ({"text_field": "\x0btext"}, "text_field", "U+000B"),
            ({"image_field": "image\x85"}, "image_field", "U+0085"),
            ({"label_from_name": "sent\x01iment"}, "label_from_name", "U+0001"),
            ({"date_field": "\x85"}, "date_field", "U+0085"),
            ({"existing_annotator": "\x0cSara"}, "existing_annotator", "U+000C"),
            ({"col_id": "\x0bid"}, "col_id", "U+000B"),
            ({"col_text": "te\x1bxt"}, "col_text", "U+001B"),
            ({"col_image": "\x7fimage"}, "col_image", "U+007F"),
            ({"col_label": "label\x08"}, "col_label", "U+0008"),
            ({"col_annotator": "\x0bannotator"}, "col_annotator", "U+000B"),
            ({"col_date": "\x0c"}, "col_date", "U+000C"),
        ]
        for overrides, field_name, code in cases:
            with self.subTest(overrides=overrides):
                status, body, location = self.import_with(**overrides)
                shown = body + urllib.parse.unquote(location or "")
                self.assertNotIn("/import-report/", location or "", shown)
                self.assertIn(field_name, shown)
                self.assertIn(code, shown)
                self.assertEqual(self.store.list_batches(), [])

    def test_padded_field_names_import_twelve(self) -> None:
        status, _, location = self.import_with(
            text_field=" text\t",
            image_field="\timage ",
            label_from_name=" sentiment\t",
            date_field="\treceived_date ",
        )
        self.assertEqual(status, 303)
        batches = self.store.list_batches()
        self.assertEqual(len(batches), 1)
        self.assertEqual(len(self.store.list_items(batches[0]["id"])), 12)
        self.assertTrue((location or "").startswith("/import-report/"))


if __name__ == "__main__":
    unittest.main()
