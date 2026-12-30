"""An issued period typed with a control character is refused by name.

Whitespace-like control characters (VT, FF, NEL) at either end of the
issuer, the note, the re-issue reason, the withdrawal reason or actor,
or the fiscal-year actor and change reason used to vanish in the
strip, so the clean spelling was recorded silently; an internal one
was stored invisibly in the name and text the issued report face and
its history carry. Each door refuses the raw value, naming the field
and the U+XXXX code, and issues or changes nothing. Tab stays allowed
everywhere, a line break stays allowed in the long texts (note and
reasons) but not in the names, and Arabic passes whole.
"""

from __future__ import annotations

import unittest

from labelward.store import Store, StoreError
from labelward.store_periods_issue_types import IssuedPeriodRow


class IssuedPeriodControlCharsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)
        self.store.set_fiscal_start_month(4, actor="Lead")

    def issue(
        self,
        issuer: str = "Lead",
        note: str = "close",
        reason: str | None = None,
    ) -> IssuedPeriodRow | None:
        return self.store.issue_period(
            "month",
            "2027-04",
            issuer=issuer,
            issued_date="2027-05-01",
            note=note,
            reason=reason,
        )

    def test_issue_refuses_control_chars_and_issues_nothing(self) -> None:
        cases = [
            ({"issuer": "Lead\x0b"}, "who issues this report", "U+000B"),
            ({"issuer": "\x85Lead"}, "who issues this report", "U+0085"),
            ({"issuer": "Le\x01ad"}, "who issues this report", "U+0001"),
            ({"issuer": "Lead\n"}, "who issues this report", "U+000A"),
            ({"note": "\x0cclose"}, "issued-period note", "U+000C"),
            ({"note": "close\x85"}, "issued-period note", "U+0085"),
            ({"note": "clo\x01se"}, "issued-period note", "U+0001"),
            ({"reason": "again\x0b"}, "issued-period reason", "U+000B"),
        ]
        for overrides, field, code in cases:
            with self.subTest(field=field, code=code):
                with self.assertRaises(StoreError) as ctx:
                    self.issue(**overrides)
                self.assertIn(field, str(ctx.exception))
                self.assertIn(code, str(ctx.exception))
                self.assertEqual(self.store.list_issued_periods(), [])

    def test_clean_arabic_issue_reissue_and_withdraw(self) -> None:
        first = self.issue(
            issuer="قائد\tالجودة", note="إغلاق الشهر\r\nكل الدفعات وصلت\tتمام"
        )
        self.assertIsNotNone(first)
        assert first is not None
        self.assertEqual(first["version_no"], 1)
        self.assertEqual(first["status"], "issued")

        with self.assertRaises(StoreError) as ctx:
            self.issue(reason="تصحيح\x0b")
        self.assertIn("issued-period reason", str(ctx.exception))
        self.assertIn("U+000B", str(ctx.exception))
        self.assertEqual(len(self.store.list_issued_periods()), 1)

        second = self.issue(reason="تصحيح بعد المراجعة\r\nسبب مكتوب")
        assert second is not None
        self.assertEqual(second["version_no"], 2)
        report_id = second["id"]

        for reason, actor, field, code in [
            ("سحب\x0c", "Lead", "issued-report withdrawal reason", "U+000C"),
            ("سحب", "\x85Lead", "who withdraws it", "U+0085"),
            ("سحب", "Lead\n", "who withdraws it", "U+000A"),
        ]:
            with self.subTest(field=field, code=code):
                with self.assertRaises(StoreError) as ctx:
                    self.store.withdraw_issued_period(report_id, reason, actor)
                self.assertIn(field, str(ctx.exception))
                self.assertIn(code, str(ctx.exception))
                standing = self.store.get_issued_period(report_id)
                assert standing is not None
                self.assertEqual(standing["status"], "issued")

        withdrawn = self.store.withdraw_issued_period(
            report_id, "سحب النسخة\r\nلسبب مكتوب", "قائد\tالجودة"
        )
        assert withdrawn is not None
        self.assertEqual(withdrawn["status"], "withdrawn")

    def test_fiscal_start_refuses_control_chars_and_changes_nothing(self) -> None:
        store = Store(":memory:")
        self.addCleanup(store.close)
        for actor, code in [("Lead\x0b", "U+000B"), ("\x85Lead", "U+0085")]:
            with self.subTest(code=code):
                with self.assertRaises(StoreError) as ctx:
                    store.set_fiscal_start_month(4, actor=actor)
                self.assertIn("who sets the fiscal year", str(ctx.exception))
                self.assertIn(code, str(ctx.exception))
                self.assertIsNone(store.fiscal_start_month())

        store.set_fiscal_start_month(4, actor="قائد\tالجودة")
        self.assertEqual(store.fiscal_start_month(), 4)

        with self.assertRaises(StoreError) as ctx:
            store.set_fiscal_start_month(5, actor="Lead", reason="تغيير\x01")
        self.assertIn("fiscal-year change reason", str(ctx.exception))
        self.assertIn("U+0001", str(ctx.exception))
        self.assertEqual(store.fiscal_start_month(), 4)

        store.set_fiscal_start_month(
            5, actor="Lead", reason="تغيير التقويم\r\nبقرار مكتوب"
        )
        self.assertEqual(store.fiscal_start_month(), 5)


if __name__ == "__main__":
    unittest.main()
