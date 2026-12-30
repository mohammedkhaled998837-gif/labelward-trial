"""Typed label set / annotator map lines (user day step 1: import).

Worked example: the clean fixture imports 12 tasks as 1 batch,
labelers سارة (Sara) and عمر (Omar) from the typed map. A label
or map name typed with a control character, a map line with no
``=`` / empty key / empty name, or a repeated map key must refuse
naming the field/line/key and its U+XXXX code, importing 0 —
never silently stripped, stored invisibly, ignored, or replaced.
Space/tab padding around labels and map lines still imports 12.
"""

import pathlib
import unittest
import urllib.parse

from tests.http_helper import HttpDay

FIXTURES = pathlib.Path(__file__).resolve().parent.parent / "fixtures"

CLEAN: dict[str, str] = {
    "batch_name": "typed-lines",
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


class ImportTypedLinesTest(unittest.TestCase):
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

    def test_poisoned_lines_refused_named_nothing_imported(self) -> None:
        cases = [
            ({"label_set": "\x0bpositive\nnegative\nneutral"}, "U+000B"),
            ({"label_set": "pos\x01itive\nnegative\nneutral"}, "U+0001"),
            ({"label_set": "positive\nnegative\x85\nneutral"}, "U+0085"),
            ({"annotator_map": "11=سارة\x1b (Sara)\n12=عمر (Omar)"}, "U+001B"),
            ({"annotator_map": "\x0c11=سارة (Sara)\n12=عمر (Omar)"}, "U+000C"),
            ({"annotator_map": "11 سارة (Sara)\n12=عمر (Omar)"}, "11"),
            ({"annotator_map": "=سارة (Sara)\n12=عمر (Omar)"}, "annotator"),
            ({"annotator_map": "11=\n12=عمر (Omar)"}, "11"),
            (
                {"annotator_map": "11=سارة (Sara)\n11=عمر (Omar)\n12=عمر (Omar)"},
                "11",
            ),
        ]
        for overrides, named in cases:
            with self.subTest(overrides=overrides):
                status, body, location = self.import_with(**overrides)
                shown = body + urllib.parse.unquote(location or "")
                self.assertNotIn("/import-report/", location or "", shown)
                self.assertIn(named, shown)
                self.assertEqual(self.store.list_batches(), [])

    def test_padded_lines_import_twelve(self) -> None:
        status, _, location = self.import_with(
            label_set=" positive \t\n\tnegative\nneutral ",
            annotator_map=" 11 = سارة (Sara) \n12=عمر (Omar)\n",
        )
        self.assertEqual(status, 303)
        batches = self.store.list_batches()
        self.assertEqual(len(batches), 1)
        self.assertEqual(len(self.store.list_items(batches[0]["id"])), 12)
        names = {entry["name"] for entry in self.store.list_labelers()}
        self.assertIn("سارة (Sara)", names)
        self.assertIn("عمر (Omar)", names)
        self.assertTrue((location or "").startswith("/import-report/"))


if __name__ == "__main__":
    unittest.main()
