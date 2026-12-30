"""The quality-bar percent is read as typed.

The batch quality bar (README step 6) used to parse the typed
percent with raw ``float()``: ``8_0`` became 80, ``8e1`` became 80,
``+80`` became 80, and whitespace-like control characters around
the digits vanished silently, so a bar the lead never wrote as a
plain percent was stored clean. Each such spelling is refused by
name, naming the typed value (and the U+XXXX code for a control
character), and no bar is set or changed. Plain digits with one
optional decimal fraction, Arabic-Indic digits, and space/tab
padding keep working; the 0-100 range is unchanged.
"""

import pathlib
import unittest

from labelward.importers import parse_label_studio
from labelward.store import Store, StoreError

FIXTURES = pathlib.Path(__file__).resolve().parent.parent / "fixtures"
LABELS = ["positive", "negative", "neutral"]
NAMES = {"11": "سارة (Sara)", "12": "عمر (Omar)"}
POISONED = [
    ("8_0", "8_0"),
    ("8e1", "8e1"),
    ("+80", "+80"),
    ("80%", "80%"),
    ("\x0b80", "U+000B"),
    ("80\x85", "U+0085"),
    ("8\x010", "U+0001"),
]


class QualityBarPercentTypedTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)
        content = (FIXTURES / "clean/label-studio-export.json").read_text(
            encoding="utf-8"
        )
        result = parse_label_studio(
            content, LABELS, annotator_map=NAMES, date_field="received_date"
        )
        batch_id, _ = self.store.create_batch_from_import(
            "bar-percent-typed", "classification", LABELS, "label_studio", result
        )
        if batch_id is None:
            raise AssertionError("clean import created no batch")
        self.batch_id = batch_id

    def bar(self) -> object:
        batch = self.store.get_batch(self.batch_id)
        if batch is None:
            raise AssertionError("batch vanished")
        return batch["quality_bar_percent"]

    def test_poisoned_spellings_refused_and_nothing_set(self) -> None:
        for typed, named in POISONED:
            with self.subTest(typed=repr(typed)):
                with self.assertRaises(StoreError) as ctx:
                    self.store.set_quality_bar(self.batch_id, typed, "ليلى")
                self.assertIn("quality bar", str(ctx.exception))
                self.assertIn(named, str(ctx.exception))
                self.assertIsNone(self.bar())

    def test_plain_and_arabic_percents_still_work(self) -> None:
        self.store.set_quality_bar(self.batch_id, "٨٠", "ليلى")
        self.assertEqual(self.bar(), 80.0)
        self.store.set_quality_bar(self.batch_id, " 82.5\t", "ليلى")
        self.assertEqual(self.bar(), 82.5)

    def test_poisoned_correction_keeps_old_bar(self) -> None:
        self.store.set_quality_bar(self.batch_id, "80", "ليلى")
        for typed, named in [("9_0", "9_0"), ("9e1", "9e1"), ("\x0c90", "U+000C")]:
            with self.subTest(typed=repr(typed)):
                with self.assertRaises(StoreError) as ctx:
                    self.store.set_quality_bar(self.batch_id, typed, "ليلى")
                self.assertIn(named, str(ctx.exception))
                self.assertEqual(self.bar(), 80.0)
        self.store.set_quality_bar(self.batch_id, "٩٠", "ليلى")
        self.assertEqual(self.bar(), 90.0)


if __name__ == "__main__":
    unittest.main()
