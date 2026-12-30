"""Typed deletion confirmations are read as typed.

Worked example: an Arabic-named batch with 2 tasks survives every
poisoned confirmation (VT/FF/NEL/SOH/LF around or inside the name) and
is deleted only by the exact clean name. An issued, archived fiscal
year 2027-04 past retention likewise survives a poisoned typed
confirmation and a poisoned period value, with no tombstone, and is
deleted only by the clean typed year.
"""

from __future__ import annotations

import tempfile
import unittest

from labelward.store import Store
from labelward.store_common import StoreError
from tests.test_project_archive import issue_year, make_batch

POISONED = [
    ("\x0b", "U+000B"),
    ("\x0c", "U+000C"),
    ("\x85", "U+0085"),
    ("\x01", "U+0001"),
    ("\n", "U+000A"),
]


class DeleteConfirmationControlCharsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)

    def test_batch_confirmation_poisoned_refused_then_clean_deletes(self) -> None:
        name = "حذف-تجربة"
        batch_id = make_batch(self.store, name, 2)
        for char, code in POISONED:
            for typed in (char + name, name + char):
                with self.subTest(code=code, typed=repr(typed)):
                    with self.assertRaises(StoreError) as ctx:
                        self.store.delete_batch(batch_id, typed)
                    self.assertIn("batch name confirmation", str(ctx.exception))
                    self.assertIn(code, str(ctx.exception))
                    self.assertIsNotNone(self.store.get_batch(batch_id))
                    self.assertEqual(len(self.store.list_items(batch_id)), 2)
        with self.assertRaises(StoreError) as ctx:
            self.store.delete_batch(batch_id, "حذف\x85تجربة")
        self.assertIn("U+0085", str(ctx.exception))
        self.assertIsNotNone(self.store.get_batch(batch_id))
        # Tab around the exact name canonicalises, as on the other
        # typed-value doors; the clean Arabic name deletes.
        self.store.delete_batch(batch_id, "\t" + name + "\t")
        self.assertIsNone(self.store.get_batch(batch_id))

    def test_year_confirmation_poisoned_refused_then_clean_deletes(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            issue_year(self.store)
            self.store.archive_year(
                "2027-04", folder, retention_until="2030-04-01", actor="Lead"
            )
            batches_before = len(self.store.list_batches())
            self.assertGreater(batches_before, 0)
            for char, code in POISONED:
                with self.subTest(code=code):
                    with self.assertRaises(StoreError) as ctx:
                        self.store.delete_year(
                            "2027-04",
                            typed_period=char + "2027-04",
                            reason="Retention passed",
                            actor="Lead",
                            today="2030-04-02",
                        )
                    self.assertIn("fiscal year confirmation", str(ctx.exception))
                    self.assertIn(code, str(ctx.exception))
                    self.assertEqual(len(self.store.list_batches()), batches_before)
                    self.assertEqual(self.store.list_tombstones(), [])
            with self.assertRaises(StoreError) as ctx:
                self.store.delete_year(
                    "\x852027-04",
                    typed_period="2027-04",
                    reason="Retention passed",
                    actor="Lead",
                    today="2030-04-02",
                )
            self.assertIn("fiscal year", str(ctx.exception))
            self.assertIn("U+0085", str(ctx.exception))
            self.assertEqual(len(self.store.list_batches()), batches_before)
            self.assertEqual(self.store.list_tombstones(), [])
            tombstone = self.store.delete_year(
                "2027-04",
                typed_period="2027-04",
                reason="Retention passed",
                actor="Lead",
                today="2030-04-02",
            )
            self.assertEqual(tombstone["period"], "2027-04")
            self.assertEqual(len(self.store.list_tombstones()), 1)


if __name__ == "__main__":
    unittest.main()
