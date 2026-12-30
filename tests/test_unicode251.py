"""Visually identical guideline labels + huge text."""

import unittest

from labelward.store import Store, StoreError


class Unicode251Test(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)

    def test_precomposed_vs_combining_duplicate_refused(self) -> None:
        with self.assertRaises(StoreError) as ctx:
            self.store.create_instruction_set(
                "uni251", ["café251", "café251"], "text", "Lead251"
            )
        self.assertIn("duplicate", str(ctx.exception).lower())
        self.assertEqual(self.store.list_instruction_sets(), [])

    def test_zero_width_duplicate_refused(self) -> None:
        with self.assertRaises(StoreError):
            self.store.create_instruction_set(
                "zw251", ["a251", "a​251"], "text", "Lead251"
            )
        self.assertEqual(self.store.list_instruction_sets(), [])

    def test_labels_stored_canonical_nfc_no_zw(self) -> None:
        iset = self.store.create_instruction_set(
            "canon251", ["café251", "b​251"], "text", "Lead251"
        )
        self.assertEqual(iset["label_set"], ["café251", "b251"])

    def test_case_variants_refused(self) -> None:
        # Label identity ignores letter case,
        # as batch labels already did; A251/a251 are one label.
        with self.assertRaises(StoreError) as ctx:
            self.store.create_instruction_set(
                "case251", ["A251", "a251"], "text", "Lead251"
            )
        self.assertIn("duplicate", str(ctx.exception).lower())
        self.assertEqual(self.store.list_instruction_sets(), [])

    def test_huge_instruction_text_refused_named(self) -> None:
        with self.assertRaises(StoreError) as ctx:
            self.store.create_instruction_set(
                "huge251", ["x251"], "y" * 300000, "Lead251"
            )
        self.assertIn("300000", str(ctx.exception))
        self.assertEqual(self.store.list_instruction_sets(), [])

    def test_huge_new_version_refused(self) -> None:
        iset = self.store.create_instruction_set("v251", ["x251"], "short", "Lead251")
        with self.assertRaises(StoreError):
            self.store.add_instruction_version(
                iset["id"], "y" * 300000, "why251", "Lead251"
            )
        self.assertEqual(len(self.store.list_instruction_sets()[0]["versions"]), 1)


if __name__ == "__main__":
    unittest.main()
