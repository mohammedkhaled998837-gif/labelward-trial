"""Accepting a single label typed with a control character is refused.

Whitespace-like control characters (VT, FF, NEL) at either end of the
written acceptance reason or the acceptor's name used to vanish in
the strip, so the clean spelling was stored silently; an internal
one was stored invisibly in the acceptance the quality report
carries. The accept-single door, the bulk door (even when no single
is eligible), and the undo door refuse the raw value, naming the
field and the U+XXXX code, and change nothing. Tab stays allowed in
both, a line break stays allowed in the reason (long text) but not
in a name, and Arabic passes whole.
"""

import unittest

from labelward.importers import parse_csv
from labelward.store import Store, StoreError

LABELS = ["positive", "negative", "neutral"]


class AcceptSingleControlCharsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)
        # Hand count: T2 (Sara positive) and T3 (Omar negative) are
        # the two eligible singles.
        result = parse_csv(
            "id,text,label,annotator\nT2,two,positive,Sara\nT3,three,negative,Omar\n",
            LABELS,
        )
        batch_id, _ = self.store.create_batch_from_import(
            "accept-single-control-chars", "classification", LABELS, "csv", result
        )
        if batch_id is None:
            raise AssertionError("clean import created no batch")
        self.batch_id = batch_id
        items = {i["external_id"]: i for i in self.store.list_items(batch_id)}
        self.t2 = items["T2"]["id"]
        self.t3 = items["T3"]["id"]

    def accepted(self, item_id: int) -> object:
        return self.store.item_state(item_id)["accepted_single"]

    def final_label(self, item_id: int) -> object:
        final = self.store.item_state(item_id)["final"]
        return final["label"] if isinstance(final, dict) else None

    def test_reason_and_acceptor_refuse_control_chars(self) -> None:
        cases = [
            ("checked\x0b", "Lead", "acceptance reason", "U+000B"),
            ("\x0cchecked", "Lead", "acceptance reason", "U+000C"),
            ("checked\x85", "Lead", "acceptance reason", "U+0085"),
            ("che\x01cked", "Lead", "acceptance reason", "U+0001"),
            ("checked", "Lead\x0b", "who accepts this single label", "U+000B"),
            ("checked", "\x85Lead", "who accepts this single label", "U+0085"),
            ("checked", "Lead\nOne", "who accepts this single label", "U+000A"),
        ]
        for reason, acceptor, field, code in cases:
            with self.subTest(field=field, code=code):
                with self.assertRaises(StoreError) as ctx:
                    self.store.accept_single(self.t2, acceptor, reason)
                self.assertIn(field, str(ctx.exception))
                self.assertIn(code, str(ctx.exception))
                self.assertIsNone(self.accepted(self.t2))
                self.assertIsNone(self.store.item_state(self.t2)["final"])

    def test_bulk_refuses_poisoned_and_accepts_none_then_clean_two(self) -> None:
        with self.assertRaises(StoreError) as ctx:
            self.store.accept_all_singles(self.batch_id, "Lead", "checked\x0b")
        self.assertIn("acceptance reason", str(ctx.exception))
        self.assertIn("U+000B", str(ctx.exception))
        self.assertIsNone(self.accepted(self.t2))
        self.assertIsNone(self.accepted(self.t3))

        accepted = self.store.accept_all_singles(
            self.batch_id, "ليلى\tالقائدة", "اتفحصت\r\nوالسبب مكتوب"
        )
        self.assertEqual(sorted(accepted), ["T2", "T3"])
        self.assertEqual(self.final_label(self.t2), "positive")
        self.assertEqual(self.final_label(self.t3), "negative")
        row = self.accepted(self.t2)
        if not isinstance(row, dict):
            raise AssertionError("clean bulk acceptance was not saved")
        self.assertEqual(row["accepted_by"], "ليلى\tالقائدة")
        self.assertEqual(row["reason"], "اتفحصت\r\nوالسبب مكتوب")

        # No single is eligible any more; a poisoned bulk value is
        # still refused by name, not answered with an empty list.
        with self.assertRaises(StoreError) as ctx:
            self.store.accept_all_singles(self.batch_id, "Lead\x0c", "checked")
        self.assertIn("who accepts this single label", str(ctx.exception))
        self.assertIn("U+000C", str(ctx.exception))

    def test_arabic_accept_then_poisoned_undo_refused_clean_undo_works(
        self,
    ) -> None:
        reason = "تصنيف واحد\tكافي هنا\nوالجملة واضحة"
        self.store.accept_single(self.t2, "ليلى\tالقائدة", reason)
        row = self.accepted(self.t2)
        if not isinstance(row, dict):
            raise AssertionError("clean acceptance was not saved")
        self.assertEqual(row["reason"], reason)
        self.assertEqual(row["accepted_by"], "ليلى\tالقائدة")
        self.assertEqual(self.final_label(self.t2), "positive")

        for actor, code in [("Lead\x0b", "U+000B"), ("\x85Lead", "U+0085")]:
            with self.subTest(code=code):
                with self.assertRaises(StoreError) as ctx:
                    self.store.undo_accept_single(self.t2, actor)
                self.assertIn("who undoes this acceptance", str(ctx.exception))
                self.assertIn(code, str(ctx.exception))
                self.assertIsNotNone(self.accepted(self.t2))

        self.assertTrue(self.store.undo_accept_single(self.t2, "ليلى\tالقائدة"))
        self.assertIsNone(self.accepted(self.t2))
        self.assertIsNone(self.store.item_state(self.t2)["final"])


if __name__ == "__main__":
    unittest.main()
