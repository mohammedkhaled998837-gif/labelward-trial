"""A batch name typed with a control character is refused by name.

Whitespace-like control characters (VT, FF, NEL) used to vanish in
canonicalisation, so the clean spelling was stored silently; an
internal non-whitespace control character was stored invisibly.
Both doors that take a typed batch name -- importing a batch and
renaming it -- refuse the raw value, naming the field and the
U+XXXX code, and save nothing. Tab stays allowed and Arabic names
pass whole.
"""

import pathlib
import unittest
from typing import cast

from labelward.import_common import ImportResult
from labelward.importers import parse_label_studio
from labelward.store import Store, StoreError

FIXTURES = pathlib.Path(__file__).resolve().parent.parent / "fixtures"
LABELS = ["positive", "negative", "neutral"]


def seed_result() -> ImportResult:
    content = (FIXTURES / "clean/label-studio-export.json").read_text(encoding="utf-8")
    return parse_label_studio(
        content,
        LABELS,
        annotator_map={"11": "سارة", "12": "عمر"},
        date_field="received_date",
    )


class BatchNameControlCharsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)

    def import_named(self, name: str) -> tuple[int | None, int]:
        return cast(
            "tuple[int | None, int]",
            self.store.create_batch_from_import(
                name,
                "classification",
                LABELS,
                "label_studio",
                seed_result(),
            ),
        )

    def test_import_refuses_control_chars_and_saves_nothing(self) -> None:
        cases = [
            ("Alpha\x0b", "U+000B"),
            ("\x0cAlpha", "U+000C"),
            ("Alpha\x85", "U+0085"),
            ("Al\x01pha", "U+0001"),
        ]
        for name, code in cases:
            with self.subTest(code=code):
                with self.assertRaises(StoreError) as ctx:
                    self.import_named(name)
                self.assertIn("batch name", str(ctx.exception))
                self.assertIn(code, str(ctx.exception))
                self.assertEqual(self.store.list_batches(), [])

    def test_import_arabic_name_with_tab_stored(self) -> None:
        batch_id, _ = self.import_named("دفعة\tيناير")
        self.assertIsNotNone(batch_id)
        rows = self.store.list_batches()
        self.assertEqual([row["name"] for row in rows], ["دفعة يناير"])

    def test_rename_refuses_control_chars_and_keeps_old_name(self) -> None:
        batch_id, _ = self.import_named("Alpha")
        if batch_id is None:
            self.fail("seed import created no batch")
        for name, code in [("Alpha\x0b", "U+000B"), ("\x85Alpha", "U+0085")]:
            with self.subTest(code=code):
                with self.assertRaises(StoreError) as ctx:
                    self.store.rename_batch(batch_id, name)
                self.assertIn("batch name", str(ctx.exception))
                self.assertIn(code, str(ctx.exception))
                rows = self.store.list_batches()
                self.assertEqual([row["name"] for row in rows], ["Alpha"])
        self.store.rename_batch(batch_id, "دفعة يناير")
        self.assertEqual(self.store.list_batches()[0]["name"], "دفعة يناير")


if __name__ == "__main__":
    unittest.main()
