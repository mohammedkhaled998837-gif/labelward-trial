"""Typed import choices (user day step 1: import a batch).

Worked example: the clean fixture imports 12 tasks as 1 batch.
A choice typed with a control character around it, or a value the
form never offered (date_order/box_coord included), must refuse
naming the field and the typed value/U+XXXX code, importing 0.
Space/tab padding around a shown choice still imports the 12.
"""

import pathlib
import unittest
import urllib.parse

from tests.http_helper import HttpDay

FIXTURES = pathlib.Path(__file__).resolve().parent.parent / "fixtures"

CLEAN: dict[str, str] = {
    "batch_name": "choice-typed",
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


class ImportChoicesTypedTest(unittest.TestCase):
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

    def test_poisoned_choices_refused_named_nothing_imported(self) -> None:
        cases = [
            ({"format": "\x0blabel_studio"}, "U+000B"),
            ({"format": "banana"}, "banana"),
            ({"task_type": "banana"}, "banana"),
            ({"task_type": "classification\x85"}, "U+0085"),
            ({"encoding": "\x0cutf-8"}, "U+000C"),
            ({"encoding": "latin-1"}, "latin-1"),
            ({"delimiter": "banana"}, "banana"),
            ({"date_order": "banana"}, "banana"),
            ({"date_order": "day_first\x0b"}, "U+000B"),
            ({"box_coord": "banana"}, "banana"),
        ]
        for overrides, named in cases:
            with self.subTest(overrides=overrides):
                status, body, location = self.import_with(**overrides)
                shown = body + urllib.parse.unquote(location or "")
                self.assertNotIn("/import-report/", location or "", shown)
                self.assertIn(named, shown)
                self.assertEqual(self.store.list_batches(), [])

    def test_padded_shown_choices_import_twelve(self) -> None:
        status, _, location = self.import_with(
            format=" label_studio\t",
            task_type="\tclassification ",
            encoding=" utf-8 ",
        )
        self.assertEqual(status, 303)
        batches = self.store.list_batches()
        self.assertEqual(len(batches), 1)
        self.assertEqual(len(self.store.list_items(batches[0]["id"])), 12)
        self.assertTrue((location or "").startswith("/import-report/"))


if __name__ == "__main__":
    unittest.main()
