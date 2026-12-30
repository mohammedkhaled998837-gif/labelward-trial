"""Payment money audit: overpay, partial, correction after payment.

Hand-calculated first: Sara 20 h x 50 = 1000.00, Omar 10 h x 40 =
400.00, batch total 1400.00 EGP. Paying Sara leaves paid 1000.00,
remaining 400.00, 71.43%. Paying Sara again is refused naming the
first payment reference and changes nothing. Paying Omar leaves
paid 1400.00, remaining 0.00, 100.00%. Correcting Sara to 21 h
afterwards makes the statement 1450.00 while the copied batch stays
1400.00; the statement screen shows both totals, and a second batch
is refused naming the standing one, so the extra 50.00 cannot be
paid twice by accident.
"""

import unittest

from labelward.store_common import StoreError
from tests.http_helper import HttpDay


class PaymentAuditTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        ids = {}
        for name in ("Sara", "Omar"):
            row, _ = self.store.add_labeler(name)
            ids[name] = row["id"]
        self.statement_id = self.store.create_wage_statement(
            "2026-12-21", "2026-12-27", "EGP", "2", created_by="QA lead"
        )
        self.store.add_wage_entry(
            self.statement_id, ids["Sara"], "20", "50", recorded_by="QA lead"
        )
        self.store.add_wage_entry(
            self.statement_id, ids["Omar"], "10", "40", recorded_by="QA lead"
        )

    def tearDown(self) -> None:
        self.day.close()

    def test_overpay_partial_and_correction_after_payment(self) -> None:
        store, day = self.store, self.day
        batch_id = store.create_payout_batch(
            self.statement_id, "PAY-1", "bank", "QA lead"
        )
        batch = store.get_payout_batch(batch_id)
        assert batch is not None
        self.assertEqual(
            (batch["total"], batch["paid_total"], batch["remaining"]),
            ("1400.00", "0.00", "1400.00"),
        )
        lines = {line["labeler_name"]: line["id"] for line in batch["lines"]}

        store.mark_payout_paid(
            batch_id, lines["Sara"], "2026-12-28", "QA lead", "TXN-1"
        )
        batch = store.get_payout_batch(batch_id)
        assert batch is not None
        self.assertEqual(
            (batch["paid_total"], batch["remaining"], batch["paid_percent"]),
            ("1000.00", "400.00", "71.43"),
        )

        with self.assertRaises(StoreError) as caught:
            store.mark_payout_paid(
                batch_id, lines["Sara"], "2026-12-28", "QA lead", "TXN-2"
            )
        self.assertIn("Sara is already marked paid (TXN-1)", str(caught.exception))
        batch = store.get_payout_batch(batch_id)
        assert batch is not None
        self.assertEqual(
            (batch["paid_total"], batch["remaining"]), ("1000.00", "400.00")
        )

        store.mark_payout_paid(
            batch_id, lines["Omar"], "2026-12-29", "QA lead", "TXN-3"
        )
        batch = store.get_payout_batch(batch_id)
        assert batch is not None
        self.assertEqual(
            (batch["paid_total"], batch["remaining"], batch["paid_percent"]),
            ("1400.00", "0.00", "100.00"),
        )

        statement = store.get_wage_statement(self.statement_id)
        assert statement is not None
        entry = next(e for e in statement["entries"] if e["labeler_name"] == "Sara")
        store.correct_wage_entry(
            self.statement_id,
            entry["id"],
            "21",
            "50",
            reason="late timesheet",
            actor="QA lead",
        )
        statement = store.get_wage_statement(self.statement_id)
        batch = store.get_payout_batch(batch_id)
        assert statement is not None and batch is not None
        self.assertEqual(statement["total_pay"], "1450.00")
        self.assertEqual(
            (batch["total"], batch["paid_total"], batch["remaining"]),
            ("1400.00", "1400.00", "0.00"),
        )
        with self.assertRaises(StoreError) as caught:
            store.create_payout_batch(self.statement_id, "PAY-2", "bank", "QA lead")
        self.assertIn(
            "already has a standing payout batch ('PAY-1')", str(caught.exception)
        )

        status, page = day.get(f"/wages/{self.statement_id}")
        self.assertEqual(status, 200)
        self.assertIn("1450.00", page)
        self.assertIn("paid 1400.00 of 1400.00 EGP, remaining 0.00", page)
        status, raw, _ = day.request("GET", f"/payout/{batch_id}.csv")
        self.assertEqual(status, 200)
        text = raw.decode("utf-8")
        self.assertIn("Total,1400.00,EGP", text)
        self.assertIn("Paid,1400.00,EGP,100.00%", text)
        self.assertIn("Remaining,0.00,EGP", text)


if __name__ == "__main__":
    unittest.main()
