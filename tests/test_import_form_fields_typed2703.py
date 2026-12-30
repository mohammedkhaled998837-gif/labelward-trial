"""Remaining typed import-form fields (user day step 1: import).

Worked example: the clean fixture imports 12 tasks as 1 batch.
A batch name, project answer, new-project name, recorded date, or
project actor typed with a control character must refuse naming the
field and its U+XXXX code, importing 0 — never stripped to the clean
value nobody typed cleanly, and never read as blank so today / no
actor silently replaces it. Space/tab padding still imports 12.
"""

import pathlib
import unittest
import urllib.parse

from tests.http_helper import HttpDay

FIXTURES = pathlib.Path(__file__).resolve().parent.parent / "fixtures"

CLEAN: dict[str, str] = {
    "batch_name": "typed-form-fields",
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


class ImportFormFieldsTypedTest(unittest.TestCase):
    def setUp(self) -> None:
        self.raw = (FIXTURES / "clean/label-studio-export.json").read_bytes()

    def import_with(
        self, day: HttpDay, **overrides: str
    ) -> tuple[int, str, str | None]:
        fields = dict(CLEAN)
        fields.update(overrides)
        result: tuple[int, str, str | None] = day.post_multipart(
            "/import", fields, "batch_file", "label-studio-export.json", self.raw
        )
        return result

    def test_poisoned_form_fields_refused_named_nothing_imported(self) -> None:
        cases = [
            ({"batch_name": "\x0btyped-form-fields"}, "batch_name", "U+000B"),
            ({"project_answer": "\x0bnone"}, "project_answer", "U+000B"),
            (
                {
                    "project_answer": "new",
                    "project_new_name": "\x0cTyped Project",
                    "project_actor": "Sara",
                },
                "project_new_name",
                "U+000C",
            ),
            ({"recorded_date": "\x852027-04-15"}, "recorded_date", "U+0085"),
            ({"recorded_date": "\x85"}, "recorded_date", "U+0085"),
            (
                {
                    "project_answer": "new",
                    "project_new_name": "Typed Project",
                    "project_actor": "\x0bSara",
                },
                "project_actor",
                "U+000B",
            ),
            (
                {
                    "project_answer": "new",
                    "project_new_name": "Typed Project",
                    "project_actor": "\x0c",
                },
                "project_actor",
                "U+000C",
            ),
        ]
        for overrides, field_name, code in cases:
            with self.subTest(overrides=overrides):
                day = HttpDay()
                try:
                    status, body, location = self.import_with(day, **overrides)
                    shown = body + urllib.parse.unquote(location or "")
                    self.assertNotIn("/import-report/", location or "", shown)
                    self.assertIn(field_name, shown)
                    self.assertIn(code, shown)
                    self.assertEqual(day.store.list_batches(), [])
                finally:
                    day.close()

    def test_padded_form_fields_import_twelve(self) -> None:
        day = HttpDay()
        try:
            status, _, location = self.import_with(
                day,
                batch_name=" typed-form-fields\t",
                recorded_date="\t2027-04-15 ",
            )
            self.assertEqual(status, 303)
            batches = day.store.list_batches()
            self.assertEqual(len(batches), 1)
            self.assertEqual(batches[0]["name"], "typed-form-fields")
            self.assertEqual(batches[0]["recorded_date"], "2027-04-15")
            self.assertEqual(len(day.store.list_items(batches[0]["id"])), 12)
            self.assertTrue((location or "").startswith("/import-report/"))
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
