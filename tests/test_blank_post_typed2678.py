"""Blank POST values read as typed (user day: every screen form).

Worked example: the clean fixture batch has 12 tasks; after one
adjudication some are final and some unfinished, so a confirmed
exclude delivers + excludes = 12, both at least 1. A confirmation
checkbox sent blank (``exclude_unfinished=``) is a typed value that
is not ``1``, so it refuses naming the field and delivers nothing;
it must not drop out of the body and read as unticked. A field sent
twice, once blank and once with a value (``name=&name=X``), is the
ambiguous repeat the duplicate-field refusal exists for; it must
not silently keep X. A single clean name adds exactly one labeler,
and a blank optional field still reads blank.
"""

import hashlib
import pathlib
import unittest
import urllib.parse

from labelward.importers import parse_label_studio
from tests.http_helper import HttpDay

FIXTURES = pathlib.Path(__file__).resolve().parent.parent / "fixtures"
LABELS = ["positive", "negative", "neutral"]


class BlankPostTypedTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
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
            "blank post typed",
            "classification",
            LABELS,
            "label_studio",
            result,
            content_hash=hashlib.sha256(content.encode()).hexdigest(),
        )
        if batch_id is None:
            raise AssertionError("import created no batch")
        self.batch_id = batch_id
        item = self.store.list_items(batch_id)[4]
        self.store.adjudicate(
            item["id"],
            [{"label": "negative", "bbox": None, "coord": None}],
            "A week with no reply is a complaint.",
            "QA lead",
        )

    def tearDown(self) -> None:
        self.day.close()

    def test_blank_checkbox_refused_named_then_confirmed_delivers(self) -> None:
        status, body, location = self.day.post_form(
            f"/batch/{self.batch_id}/deliver",
            {"format": "csv", "created_by": "QA lead", "exclude_unfinished": ""},
        )
        shown = body + urllib.parse.unquote(location or "")
        self.assertIn("exclude_unfinished", shown)
        self.assertNotEqual(status, 500)
        self.assertEqual(self.store.list_deliveries(self.batch_id), [])
        status, _, _ = self.day.post_form(
            f"/batch/{self.batch_id}/deliver",
            {"format": "csv", "created_by": "QA lead", "exclude_unfinished": "1"},
        )
        self.assertEqual(status, 303)
        deliveries = self.store.list_deliveries(self.batch_id)
        self.assertEqual(len(deliveries), 1)
        self.assertGreaterEqual(deliveries[0]["delivered_count"], 1)
        self.assertGreaterEqual(deliveries[0]["excluded_count"], 1)
        self.assertEqual(
            deliveries[0]["delivered_count"] + deliveries[0]["excluded_count"], 12
        )

    def test_blank_plus_value_repeat_refused_nothing_saved(self) -> None:
        before = [entry["name"] for entry in self.store.list_labelers()]
        status, body, _ = self.day.post_form("/labelers", {"name": ["", "Blank2678"]})
        self.assertEqual(status, 400)
        self.assertIn("name", body)
        self.assertIn("nothing was saved", body)
        self.assertEqual(
            [entry["name"] for entry in self.store.list_labelers()], before
        )
        status, _, location = self.day.post_form(
            "/labelers", {"name": "Blank2678", "joined_date": ""}
        )
        self.assertEqual(status, 303)
        self.assertNotIn("err=", location or "")
        names = [entry["name"] for entry in self.store.list_labelers()]
        self.assertEqual(names.count("Blank2678"), 1)


if __name__ == "__main__":
    unittest.main()
