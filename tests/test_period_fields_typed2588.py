"""Period fields are read as typed, not trimmed or re-spelled.

Worked example: fiscal start April (4). Month 2027-04 bounds are
2027-04-01..2027-04-30. A batch of 3 tasks recorded 2027-04-15 is
the only batch, so the April month report imports 3. Spellings such
as ``2_27-04`` (raw int() reads year 227), ``2027-+4``, a fiscal
month ``1_0`` (raw int() reads 10), or VT/FF/NEL padding that
strip() would silently drop must be refused by name and change
nothing; Arabic-Indic digits and space/tab padding are the same
period as typed.
"""

import unittest

from labelward.importers import parse_csv
from labelward.store import Store, StoreError

LABELS = ["positive", "negative"]


class PeriodFieldsTypedTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        result = parse_csv("id,text\n1,أ\n2,ب\n3,ج\n", LABELS)
        assert not result["errors"], result["errors"]
        self.store.create_batch_from_import(
            "April batch",
            "classification",
            LABELS,
            "csv",
            result,
            recorded_date="2027-04-15",
        )

    def test_fiscal_month_spellings_refused_by_name(self) -> None:
        for typed, named in (
            ("1_0", "1_0"),
            ("+4", "+4"),
            ("\x0b4", "U+000B"),
            ("4\x85", "U+0085"),
            ("4.0", "4.0"),
        ):
            with self.subTest(typed=typed):
                with self.assertRaises(StoreError) as caught:
                    self.store.set_fiscal_start_month(typed, "Lead")
                self.assertIn(named, str(caught.exception))
                self.assertIsNone(self.store.fiscal_start_month())
        self.assertEqual(self.store.set_fiscal_start_month("٤", "Lead"), 4)
        self.assertEqual(self.store.fiscal_start_month(), 4)

    def test_period_spellings_refused_by_name(self) -> None:
        self.store.set_fiscal_start_month(4, "Lead")
        for typed, named in (
            ("2_27-04", "2_27-04"),
            ("2027-+4", "2027-+4"),
            ("2027- 4", "2027- 4"),
            ("\x0c2027-04", "U+000C"),
            ("2027-04\x85", "U+0085"),
        ):
            with self.subTest(typed=typed):
                with self.assertRaises(StoreError) as caught:
                    self.store.period_view("month", typed)
                self.assertIn(named, str(caught.exception))
        view = self.store.period_view("month", "٢٠٢٧-٠٤")
        self.assertEqual(view["start"], "2027-04-01")
        self.assertEqual(view["end"], "2027-04-30")
        padded = self.store.period_view("month", " 2027-04\t")
        self.assertEqual(padded["start"], "2027-04-01")

    def test_level_spelling_refused_by_name(self) -> None:
        self.store.set_fiscal_start_month(4, "Lead")
        for typed, named in (("Month", "Month"), ("\x0bmonth", "U+000B")):
            with self.subTest(typed=typed):
                with self.assertRaises(StoreError) as caught:
                    self.store.period_view(typed, "2027-04")
                self.assertIn(named, str(caught.exception))

    def test_month_dates_control_padding_refused_by_name(self) -> None:
        for start, end, named in (
            ("\x0b2027-04-01", "2027-04-30", "U+000B"),
            ("2027-04-01", "2027-04-30\x0c", "U+000C"),
            ("2027-04-01\x85", "2027-04-30", "U+0085"),
        ):
            with self.subTest(start=start, end=end):
                with self.assertRaises(StoreError) as caught:
                    self.store.month(start, end)
                self.assertIn(named, str(caught.exception))
        report = self.store.month(" 2027-04-01\t", "2027-04-30")
        self.assertEqual(report["totals"]["imported"], 3)


if __name__ == "__main__":
    unittest.main()
