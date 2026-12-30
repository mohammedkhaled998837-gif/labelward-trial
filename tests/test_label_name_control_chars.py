"""A label typed with a control character is refused by name.

Whitespace-like control characters (VT, FF, NEL) used to vanish in
canonicalisation, so the clean spelling entered the label set
silently; an internal non-whitespace control character was stored
invisibly. Both doors that take a typed label -- adding to the set
and renaming -- refuse the raw value, naming the field and the
U+XXXX code, and save nothing. Tab stays allowed and Arabic labels
pass whole.
"""

import unittest

from labelward.importers import parse_csv
from labelward.store import Store, StoreError

LABELS = ["positive", "negative", "neutral"]


class LabelNameControlCharsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)
        result = parse_csv("id,text,label,annotator\nT1,one,positive,Sara\n", LABELS)
        batch_id, _ = self.store.create_batch_from_import(
            "control-chars", "classification", LABELS, "csv", result
        )
        if batch_id is None:
            raise AssertionError("clean import created no batch")
        self.batch_id = batch_id

    def label_set(self) -> list[str]:
        batch = self.store.get_batch(self.batch_id)
        if batch is None:
            raise AssertionError("batch vanished")
        return list(batch["label_set"])

    def test_add_refuses_control_chars_and_saves_nothing(self) -> None:
        cases = [
            ("spam\x0b", "U+000B"),
            ("\x0cspam", "U+000C"),
            ("spam\x85", "U+0085"),
            ("sp\x01am", "U+0001"),
        ]
        for label, code in cases:
            with self.subTest(code=code):
                with self.assertRaises(StoreError) as ctx:
                    self.store.add_label(self.batch_id, label)
                self.assertIn("label name", str(ctx.exception))
                self.assertIn(code, str(ctx.exception))
                self.assertEqual(self.label_set(), LABELS)

    def test_add_arabic_label_with_tab_stored(self) -> None:
        labels = self.store.add_label(self.batch_id, "إيجابي\tجدا")
        self.assertEqual(labels, LABELS + ["إيجابي جدا"])
        self.assertEqual(self.label_set(), LABELS + ["إيجابي جدا"])

    def test_rename_refuses_control_chars_and_keeps_old_label(self) -> None:
        for label, code in [("mixed\x0b", "U+000B"), ("\x85mixed", "U+0085")]:
            with self.subTest(code=code):
                with self.assertRaises(StoreError) as ctx:
                    self.store.rename_label(self.batch_id, "neutral", label)
                self.assertIn("label name", str(ctx.exception))
                self.assertIn(code, str(ctx.exception))
                self.assertEqual(self.label_set(), LABELS)
        self.store.rename_label(self.batch_id, "neutral", "محايد")
        self.assertEqual(self.label_set(), ["positive", "negative", "محايد"])


if __name__ == "__main__":
    unittest.main()
