"""An exclusion reason or excluder typed with a control character
is refused by name.

Whitespace-like control characters (VT, FF, NEL) used to vanish in
the strip and the clean spelling be stored silently, and an internal
non-whitespace control character was stored invisibly in the reason
and name that appear in the quality report and the history.
"""

import pathlib
import unittest

from labelward.importers import parse_label_studio
from labelward.store import Store, StoreError

FIXTURES = pathlib.Path(__file__).resolve().parent.parent / "fixtures"
LABELS = ["positive", "negative", "neutral"]
NAMES = {"11": "سارة", "12": "عمر"}


class ExclusionControlCharsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)
        content = (FIXTURES / "clean/label-studio-export.json").read_text(
            encoding="utf-8"
        )
        result = parse_label_studio(
            content, LABELS, annotator_map=NAMES, date_field="received_date"
        )
        self.batch_id, _ = self.store.create_batch_from_import(
            "exclusion-control-chars",
            "classification",
            LABELS,
            "label_studio",
            result,
        )
        self.items = {i["external_id"]: i for i in self.store.list_items(self.batch_id)}
        self.item_id = self.items["11"]["id"]

    def exclusion(self) -> object:
        return self.store.item_state(self.item_id)["exclusion"]

    def test_reason_refuses_control_chars_and_saves_nothing(self) -> None:
        for reason, code in (
            ("duplicate\x0b", "U+000B"),
            ("\x0cduplicate", "U+000C"),
            ("duplicate\x85", "U+0085"),
            ("dup\x01licate", "U+0001"),
        ):
            with self.assertRaises(StoreError) as ctx:
                self.store.exclude_item(self.item_id, reason, "Lead")
            message = str(ctx.exception)
            self.assertIn("exclusion reason", message)
            self.assertIn(code, message)
            self.assertIsNone(self.exclusion())

    def test_excluder_refuses_control_chars_and_saves_nothing(self) -> None:
        for name, code in (
            ("Lead\x0b", "U+000B"),
            ("\x85Lead", "U+0085"),
            ("Lead\nOne", "U+000A"),
        ):
            with self.assertRaises(StoreError) as ctx:
                self.store.exclude_item(self.item_id, "duplicate", name)
            message = str(ctx.exception)
            self.assertIn("who excludes this task", message)
            self.assertIn(code, message)
            self.assertIsNone(self.exclusion())

    def test_clean_arabic_multiline_reason_is_stored_whole(self) -> None:
        reason = "مكررة\tمن الملف\r\nالسطر التاني"
        self.store.exclude_item(self.item_id, reason, "سارة\tالمسؤولة")
        exclusion = self.exclusion()
        self.assertIsNotNone(exclusion)
        assert isinstance(exclusion, dict)
        self.assertEqual(exclusion["reason"], reason)
        self.assertEqual(exclusion["excluded_by"], "سارة\tالمسؤولة")
        # Undoing from the screen still works.
        self.assertTrue(self.store.unexclude_item(self.item_id, "سارة"))
        self.assertIsNone(self.exclusion())


if __name__ == "__main__":
    unittest.main()
