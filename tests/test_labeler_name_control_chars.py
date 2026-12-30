"""A labeler name typed with a control character is refused by name.

Whitespace-like control characters (VT, FF, NEL) used to vanish in
canonicalisation, so the clean spelling was stored silently; an
internal non-whitespace control character was stored invisibly.
Both doors that take a typed labeler name -- adding to the roster
and renaming -- refuse the raw value, naming the field and the
U+XXXX code, and save nothing. Tab stays allowed and Arabic names
pass whole.
"""

import unittest

from labelward.store import Store, StoreError


class LabelerNameControlCharsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)

    def test_add_refuses_control_chars_and_saves_nothing(self) -> None:
        cases = [
            ("Sara\x0b", "U+000B"),
            ("\x0cOmar", "U+000C"),
            ("Lina\x85", "U+0085"),
            ("Mona\x01Ali", "U+0001"),
        ]
        for name, code in cases:
            with self.subTest(code=code):
                with self.assertRaises(StoreError) as ctx:
                    self.store.add_labeler(name)
                self.assertIn("labeler name", str(ctx.exception))
                self.assertIn(code, str(ctx.exception))
                self.assertEqual(self.store.list_labelers(), [])

    def test_add_arabic_name_with_tab_stored(self) -> None:
        labeler, created = self.store.add_labeler("سارة\tعلي")
        self.assertTrue(created)
        self.assertEqual(labeler["name"], "سارة علي")
        self.assertEqual(len(self.store.list_labelers()), 1)

    def test_rename_refuses_control_chars_and_keeps_old_name(self) -> None:
        labeler, _ = self.store.add_labeler("Sara")
        for name, code in [("Sara\x0b", "U+000B"), ("\x85Sara", "U+0085")]:
            with self.subTest(code=code):
                with self.assertRaises(StoreError) as ctx:
                    self.store.rename_labeler(labeler["id"], name)
                self.assertIn("labeler name", str(ctx.exception))
                self.assertIn(code, str(ctx.exception))
                rows = self.store.list_labelers()
                self.assertEqual([row["name"] for row in rows], ["Sara"])
        self.store.rename_labeler(labeler["id"], "سارة")
        self.assertEqual(self.store.list_labelers()[0]["name"], "سارة")


if __name__ == "__main__":
    unittest.main()
