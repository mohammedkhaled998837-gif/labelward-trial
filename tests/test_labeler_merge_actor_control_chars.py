"""Who swaps, merges, or unmerges labeler records is read as typed.

A control character in that actor used to be stored invisibly in
the event history (and in merged_by), and a poisoned undo on an
already-undone merge was silently ignored as already done. All
three doors refuse the raw value, naming the field and the U+XXXX
code, and change nothing. Tab stays allowed and an Arabic actor
passes whole.
"""

import unittest

from labelward.store import Store, StoreError

POISONED = [
    ("lead\x0b", "U+000B"),
    ("\x0clead", "U+000C"),
    ("lead\x85", "U+0085"),
    ("le\x01ad", "U+0001"),
    ("lead\n", "U+000A"),
]


class LabelerMergeActorControlCharsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)
        self.sara, _ = self.store.add_labeler("Sara")
        self.omar, _ = self.store.add_labeler("Omar")

    def names(self) -> list[str]:
        return [entry["name"] for entry in self.store.list_labelers()]

    def test_swap_refuses_poisoned_actor(self) -> None:
        for actor, code in POISONED:
            with self.subTest(code=code):
                with self.assertRaises(StoreError) as ctx:
                    self.store.swap_labeler_names(
                        self.sara["id"], self.omar["id"], actor
                    )
                self.assertIn("who swaps these labeler names", str(ctx.exception))
                self.assertIn(code, str(ctx.exception))
                self.assertEqual(sorted(self.names()), ["Omar", "Sara"])
        self.store.swap_labeler_names(self.sara["id"], self.omar["id"], "ليلى\tحسن")
        self.assertEqual(self.store.get_labeler(self.sara["id"])["name"], "Omar")
        row = self.store.db.execute(
            "SELECT actor FROM events WHERE kind = 'labeler_names_swapped'"
        ).fetchone()
        self.assertEqual(row["actor"], "ليلى\tحسن")

    def test_merge_and_undo_refuse_poisoned_actor(self) -> None:
        for actor, code in POISONED:
            with self.subTest(code=code):
                with self.assertRaises(StoreError) as ctx:
                    self.store.merge_labelers(self.sara["id"], self.omar["id"], actor)
                self.assertIn("who merges these labeler records", str(ctx.exception))
                self.assertIn(code, str(ctx.exception))
                self.assertEqual(self.store.list_labeler_merges(), [])
        merge_id = self.store.merge_labelers(
            self.sara["id"], self.omar["id"], "ليلى\tحسن"
        )
        self.assertEqual(self.store.list_labeler_merges()[0]["merged_by"], "ليلى\tحسن")
        for actor, code in POISONED:
            with self.subTest(code=code):
                with self.assertRaises(StoreError) as ctx:
                    self.store.undo_merge_labelers(merge_id, actor)
                self.assertIn("who undoes this labeler merge", str(ctx.exception))
                self.assertIn(code, str(ctx.exception))
                self.assertIsNone(self.store.list_labeler_merges()[0]["undone_at"])
        self.assertTrue(self.store.undo_merge_labelers(merge_id, "ليلى\tحسن"))
        # Already undone: a poisoned actor is still refused, not ignored.
        with self.assertRaises(StoreError) as ctx:
            self.store.undo_merge_labelers(merge_id, "lead\x0c")
        self.assertIn("U+000C", str(ctx.exception))
        self.assertFalse(self.store.undo_merge_labelers(merge_id, "QA lead"))


if __name__ == "__main__":
    unittest.main()
