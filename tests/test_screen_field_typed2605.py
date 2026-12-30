"""Screen fields read as typed (every user-day step from the screen).

Worked example: adding a labeler named VT+"Sara" (Arabic) must
refuse naming the field and U+000B and add 0 labelers; the same
name with space/tab padding adds exactly 1, stored clean. Setting
a quality bar with set_by=FF+"Lead" must refuse U+000C and leave
the bar unset; set_by=" Lead " at percent 80 sets the bar to 80.0.
The shared POST reader strips Python whitespace (VT/FF/NEL
included) before store guards run, so without this the poisoned
spellings save clean from the screen.
"""

import hashlib
import pathlib
import unittest
import urllib.parse

from labelward.importers import parse_label_studio
from tests.http_helper import HttpDay

FIXTURES = pathlib.Path(__file__).resolve().parent.parent / "fixtures"
LABELS = ["positive", "negative", "neutral"]


class ScreenFieldTypedTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def refused(self, path: str, fields: dict[str, str], named: str) -> None:
        status, body, location = self.day.post_form(path, fields)
        shown = body + urllib.parse.unquote(location or "")
        self.assertIn(named, shown)
        # A refusal redirects back with err=, never a success msg=.
        self.assertNotIn("msg=", location or "")
        self.assertNotEqual(status, 500)

    def test_labeler_name_control_padding_refused(self) -> None:
        for typed, code in (("\x0bسارة", "U+000B"), ("سارة\x85", "U+0085")):
            with self.subTest(code=code):
                self.refused("/labelers", {"name": typed}, code)
                self.assertEqual(self.store.list_labelers(), [])
        status, _, _ = self.day.post_form("/labelers", {"name": " سارة\t"})
        self.assertEqual(status, 303)
        self.assertEqual([row["name"] for row in self.store.list_labelers()], ["سارة"])

    def test_quality_bar_actor_control_padding_refused(self) -> None:
        content = (FIXTURES / "clean/label-studio-export.json").read_text(
            encoding="utf-8"
        )
        result = parse_label_studio(
            content,
            LABELS,
            annotator_map={"11": "سارة (Sara)", "12": "عمر (Omar)"},
            label_from_name="sentiment",
            date_field="received_date",
        )
        batch_id, _ = self.store.create_batch_from_import(
            "screen field typed",
            "classification",
            LABELS,
            "label_studio",
            result,
            content_hash=hashlib.sha256(content.encode()).hexdigest(),
        )
        if batch_id is None:
            raise AssertionError("import created no batch")
        self.refused(
            f"/batch/{batch_id}/quality-bar",
            {"percent": "80", "set_by": "\x0cLead"},
            "U+000C",
        )
        batch = self.store.get_batch(batch_id)
        if batch is None:
            raise AssertionError("batch vanished")
        self.assertIsNone(batch["quality_bar_percent"])
        status, _, _ = self.day.post_form(
            f"/batch/{batch_id}/quality-bar",
            {"percent": "80", "set_by": " Lead "},
        )
        self.assertEqual(status, 303)
        batch = self.store.get_batch(batch_id)
        if batch is None:
            raise AssertionError("batch vanished")
        self.assertEqual(batch["quality_bar_percent"], 80.0)


if __name__ == "__main__":
    unittest.main()
