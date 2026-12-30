"""Store-level typed guards below the import form (user day step 1).

Worked example: the clean fixture imports 12 tasks as 1 batch.
The import form fields are already read as typed at the screen;
what remains is below it: the recorded date is read as typed
wherever it is entered (a control-only value must not read as
blank so the entry date silently replaces it), and who creates a
new project at import must not carry a control character stored
invisibly — refusing creates no project. Space/tab padding and an
Arabic actor import 12 tasks in 1 batch under the new project.
"""

import pathlib
import unittest
import urllib.parse

from labelward.store_common import StoreError, recorded_date
from tests.http_helper import HttpDay

FIXTURES = pathlib.Path(__file__).resolve().parent.parent / "fixtures"

CLEAN: dict[str, str] = {
    "batch_name": "typed-form-values",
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
    "project_answer": "new",
    "project_new_name": "Typed Project",
    "project_actor": "Lead",
    "recorded_date": "2027-04-10",
}


class StoreTypedGuardsTest(unittest.TestCase):
    def test_recorded_date_control_refused_named_not_blank(self) -> None:
        for value, code in [
            ("\x0b2027-04-10", "U+000B"),
            ("\x85", "U+0085"),
            ("2027-04-10\x01", "U+0001"),
        ]:
            with self.subTest(value=value):
                with self.assertRaises(StoreError) as caught:
                    recorded_date(value)
                self.assertIn("recorded date", str(caught.exception))
                self.assertIn(code, str(caught.exception))
        self.assertEqual(recorded_date("2027-04-10"), "2027-04-10")
        self.assertIsNone(recorded_date(""))
        self.assertIsNone(recorded_date(" \t"))

    def test_internal_control_actor_refused_no_project_created(self) -> None:
        day = HttpDay()
        try:
            fields = dict(CLEAN, project_actor="Le\x01ad")
            status, body, location = day.post_multipart(
                "/import",
                fields,
                "batch_file",
                "label-studio-export.json",
                (FIXTURES / "clean/label-studio-export.json").read_bytes(),
            )
            shown = body + urllib.parse.unquote(location or "")
            self.assertNotIn("/import-report/", location or "", shown)
            self.assertIn("project_actor", shown)
            self.assertIn("U+0001", shown)
            self.assertEqual(day.store.list_batches(), [])
            self.assertEqual(day.store.list_projects(), [])
            self.assertIn(status, (303, 400))
        finally:
            day.close()

    def test_padded_clean_values_import_twelve_under_new_project(self) -> None:
        day = HttpDay()
        try:
            fields = dict(
                CLEAN,
                batch_name=" typed-form-values\t",
                project_new_name="\tTyped Project ",
                project_actor=" سارة\t",
                recorded_date=" 2027-04-10\t",
            )
            status, _, location = day.post_multipart(
                "/import",
                fields,
                "batch_file",
                "label-studio-export.json",
                (FIXTURES / "clean/label-studio-export.json").read_bytes(),
            )
            self.assertEqual(status, 303)
            self.assertTrue((location or "").startswith("/import-report/"))
            batches = day.store.list_batches()
            self.assertEqual(len(batches), 1)
            self.assertEqual(len(day.store.list_items(batches[0]["id"])), 12)
            projects = day.store.list_projects()
            self.assertEqual(len(projects), 1)
            self.assertEqual(projects[0]["name"], "Typed Project")
            self.assertEqual(projects[0]["created_by"], "سارة")
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
