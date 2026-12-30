"""Leaving/return reasons and recorders refuse control characters.

Both doors used to strip the typed value only: whitespace-like
control characters (VT, FF, NEL) at either end vanished and the clean
spelling was stored silently, and an internal one was stored
invisibly in the reason or name shown on the labelers page and in
reports. The raw value is refused by name, naming the field and the
U+XXXX code, and nothing changes. Tab stays allowed, line breaks
stay allowed in the reasons, and Arabic passes whole.
"""

import unittest

from labelward.store import Store, StoreError


class LabelerLeftControlCharsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)
        labeler, _ = self.store.add_labeler("Sara2472")
        self.labeler_id = labeler["id"]

    def _row(self) -> dict[str, object]:
        rows = self.store.list_labelers()
        self.assertEqual(len(rows), 1)
        return dict(rows[0])

    def test_leaving_reason_refuses_control_chars(self) -> None:
        cases = [
            ("moved\x0b", "U+000B"),
            ("\x0cmoved", "U+000C"),
            ("moved\x85", "U+0085"),
            ("mov\x01ed", "U+0001"),
        ]
        for reason, code in cases:
            with self.subTest(code=code):
                with self.assertRaises(StoreError) as ctx:
                    self.store.mark_labeler_left(self.labeler_id, reason, "Lead2472")
                self.assertIn("labeler left reason", str(ctx.exception))
                self.assertIn(code, str(ctx.exception))
                row = self._row()
                self.assertEqual(row["status"], "active")
                self.assertIsNone(row["left_reason"])

    def test_leaving_recorder_refuses_control_chars(self) -> None:
        cases = [
            ("Lead\x0b", "U+000B"),
            ("\x85Lead", "U+0085"),
            ("Lead\nOne", "U+000A"),
        ]
        for recorded_by, code in cases:
            with self.subTest(code=code):
                with self.assertRaises(StoreError) as ctx:
                    self.store.mark_labeler_left(
                        self.labeler_id, "moved away", recorded_by
                    )
                self.assertIn("who recorded the leaving", str(ctx.exception))
                self.assertIn(code, str(ctx.exception))
                self.assertEqual(self._row()["status"], "active")

    def test_leaving_and_return_arabic_stored_whole(self) -> None:
        reason = "انتقلت لمدينة تانية\tقريبة\r\nوهترجع بعد شهر"
        row = self.store.mark_labeler_left(self.labeler_id, reason, "قائدة\tالفريق")
        self.assertIsNotNone(row)
        assert row is not None
        self.assertEqual(row["status"], "left")
        self.assertEqual(row["left_reason"], reason)
        self.assertEqual(row["left_by"], "قائدة\tالفريق")

        for bad_reason, code in [("رجعت\x0b", "U+000B")]:
            with self.assertRaises(StoreError) as ctx:
                self.store.reactivate_labeler(self.labeler_id, bad_reason, "Lead2472")
            self.assertIn("labeler return reason", str(ctx.exception))
            self.assertIn(code, str(ctx.exception))
            self.assertEqual(self._row()["status"], "left")

        with self.assertRaises(StoreError) as ctx:
            self.store.reactivate_labeler(self.labeler_id, "رجعت", "\x85Lead2472")
        self.assertIn("who recorded the return", str(ctx.exception))
        self.assertIn("U+0085", str(ctx.exception))
        self.assertEqual(self._row()["status"], "left")

        row = self.store.reactivate_labeler(
            self.labeler_id, "رجعت من السفر", "قائدة الفريق"
        )
        self.assertIsNotNone(row)
        assert row is not None
        self.assertEqual(row["status"], "active")
        self.assertIsNone(row["left_reason"])
        self.assertIsNone(row["left_by"])


if __name__ == "__main__":
    unittest.main()
