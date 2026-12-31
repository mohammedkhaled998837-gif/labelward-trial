"""Labelward 0.2.0 wages: duplicate period confirm, supplement payout.

Hand-calculated first. Mona 7.5 h x 20 = 150.00 in the first May
statement; adding her to a second statement for the same period
must name statement 1 and her 7.5 h and ask for a confirmation
mark and a reason, not refuse outright. Omar 10 h x 18.809 =
188.09 paid, corrected to 10 x 20.185 = 201.85; Sara 10 x 10 =
100.00 paid. The supplement pays Omar 201.85 - 188.09 = 13.76 and
Sara 0.00; after it is paid the correction difference is 0.00 and
the wages page still counts 20 h once. Correcting Sara down to
90.00 afterwards shows -10.00 overpaid and no payout is created.
Cancelling Mona's paid 150.00 entry while Omar's 100.00 stays
active leaves total 100.00 against 250.00 copied, difference
-150.00; the refusal names 150.00 overpaid, never paid in full
at 0.00, and creates no payout. Omar then corrected to 110.00
still gets his own 10.00 supplement, not netted against Mona.
"""

import unittest

from labelward.store_common import StoreError
from tests.http_helper import HttpDay


class Wages020Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.ids = {}
        for name in ("Mona", "Omar", "Sara"):
            row, _ = self.store.add_labeler(name)
            self.ids[name] = row["id"]

    def tearDown(self) -> None:
        self.day.close()

    def test_duplicate_period_needs_confirm_and_reason(self) -> None:
        store = self.store
        first = store.create_wage_statement(
            "2026-05-01", "2026-05-31", "EGP", "2", created_by="lead"
        )
        store.add_wage_entry(first, self.ids["Mona"], "7.5", "20", recorded_by="lead")
        second = store.create_wage_statement(
            "2026-05-01", "2026-05-31", "EGP", "2", created_by="lead"
        )
        with self.assertRaises(StoreError) as caught:
            store.add_wage_entry(
                second, self.ids["Mona"], "7.5", "20", recorded_by="lead"
            )
        message = str(caught.exception)
        self.assertIn(f"statement {first}", message)
        self.assertIn("7.5", message)
        statement = store.get_wage_statement(second)
        assert statement is not None
        self.assertEqual(statement["entries"], [])
        with self.assertRaises(StoreError):
            store.add_wage_entry(
                second,
                self.ids["Mona"],
                "7.5",
                "20",
                recorded_by="lead",
                confirm_duplicate_period=True,
            )
        store.add_wage_entry(
            second,
            self.ids["Mona"],
            "7.5",
            "20",
            recorded_by="lead",
            confirm_duplicate_period=True,
            duplicate_period_reason="second project, same month",
        )
        statement = store.get_wage_statement(second)
        assert statement is not None
        self.assertEqual(statement["total_pay"], "150.00")

    def test_supplement_pays_only_the_difference(self) -> None:
        store = self.store
        sid = store.create_wage_statement(
            "2026-05-01", "2026-05-31", "EGP", "2", created_by="lead"
        )
        omar_entry = store.add_wage_entry(
            sid, self.ids["Omar"], "10", "18.809", recorded_by="lead"
        )
        sara_entry = store.add_wage_entry(
            sid, self.ids["Sara"], "10", "10", recorded_by="lead"
        )
        batch = store.create_payout_batch(sid, "MAY", "bank", "lead")
        got = store.get_payout_batch(batch)
        assert got is not None
        self.assertEqual(got["total"], "288.09")
        for line in got["lines"]:
            store.mark_payout_paid(
                batch, line["id"], "2026-06-01", "lead", f"TX-{line['id']}"
            )
        store.correct_wage_entry(
            sid,
            omar_entry,
            "10",
            "20.185",
            reason="rate corrected",
            actor="lead",
        )
        supplement = store.create_payout_batch(sid, "MAY-SUP", "bank", "lead")
        got = store.get_payout_batch(supplement)
        assert got is not None
        self.assertEqual(
            {line["labeler_name"]: line["amount"] for line in got["lines"]},
            {"Omar": "13.76", "Sara": "0.00"},
        )
        self.assertEqual(got["total"], "13.76")
        for line in got["lines"]:
            if line["amount"] != "0.00":
                store.mark_payout_paid(
                    supplement, line["id"], "2026-06-02", "lead", "TX-SUP"
                )
        statement = store.get_wage_statement(sid)
        assert statement is not None
        self.assertEqual(statement["correction_difference"], "0.00")
        self.assertEqual(statement["total_hours"], "20")
        self.assertEqual(statement["total_pay"], "301.85")
        store.correct_wage_entry(
            sid, sara_entry, "10", "9", reason="rate corrected down", actor="lead"
        )
        statement = store.get_wage_statement(sid)
        assert statement is not None
        self.assertEqual(statement["correction_difference"], "-10.00")
        with self.assertRaises(StoreError) as caught:
            store.create_payout_batch(sid, "MAY-SUP2", "bank", "lead")
        self.assertIn("10.00", str(caught.exception))

    def test_cancelled_paid_entry_refusal_names_overpaid(self) -> None:
        store = self.store
        sid = store.create_wage_statement(
            "2026-05-01", "2026-05-31", "EGP", "2", created_by="lead"
        )
        mona_entry = store.add_wage_entry(
            sid, self.ids["Mona"], "7.5", "20", recorded_by="lead"
        )
        omar_entry = store.add_wage_entry(
            sid, self.ids["Omar"], "10", "10", recorded_by="lead"
        )
        batch = store.create_payout_batch(sid, "MAY", "bank", "lead")
        got = store.get_payout_batch(batch)
        assert got is not None
        self.assertEqual(got["total"], "250.00")
        for line in got["lines"]:
            store.mark_payout_paid(
                batch, line["id"], "2026-06-01", "lead", f"TX-{line['id']}"
            )
        store.cancel_wage_entry(
            sid, mona_entry, reason="entered in error", actor="lead"
        )
        statement = store.get_wage_statement(sid)
        assert statement is not None
        self.assertEqual(statement["total_pay"], "100.00")
        self.assertEqual(statement["copied_total"], "250.00")
        self.assertEqual(statement["correction_difference"], "-150.00")
        with self.assertRaises(StoreError) as caught:
            store.create_payout_batch(sid, "MAY-SUP", "bank", "lead")
        message = str(caught.exception)
        self.assertIn("150.00", message)
        self.assertIn("-150.00", message)
        self.assertIn("overpaid", message)
        self.assertNotIn("already paid in full", message)
        self.assertNotIn("difference is 0.00", message)
        self.assertEqual(len(store.list_payout_batches(sid)), 1)
        # Omar's own upward correction is still owed in full:
        # 110.00 - 100.00 paid = 10.00, not netted against Mona.
        store.correct_wage_entry(
            sid, omar_entry, "10", "11", reason="rate corrected", actor="lead"
        )
        supplement = store.create_payout_batch(sid, "MAY-SUP", "bank", "lead")
        got = store.get_payout_batch(supplement)
        assert got is not None
        self.assertEqual(
            {line["labeler_name"]: line["amount"] for line in got["lines"]},
            {"Omar": "10.00"},
        )
        store.mark_payout_paid(
            supplement, got["lines"][0]["id"], "2026-06-02", "lead", "TX-SUP"
        )
        statement = store.get_wage_statement(sid)
        assert statement is not None
        self.assertEqual(statement["total_pay"], "110.00")
        self.assertEqual(statement["copied_total"], "260.00")
        self.assertEqual(statement["correction_difference"], "-150.00")
        with self.assertRaises(StoreError) as caught:
            store.create_payout_batch(sid, "MAY-SUP2", "bank", "lead")
        self.assertIn("-150.00", str(caught.exception))
        self.assertEqual(len(store.list_payout_batches(sid)), 2)


if __name__ == "__main__":
    unittest.main()
