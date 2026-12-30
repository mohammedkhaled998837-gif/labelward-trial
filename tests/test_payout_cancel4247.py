"""Cancelling a partly-paid payout batch must not allow double pay.

Hand-calculated first: Mona 10 h x 60 = 600.00, Karl 5 h x 40 =
200.00, batch total 800.00 EGP. Paying Mona (TXN-A) is paid 600.00,
remaining 200.00. Cancelling then is refused naming Mona and TXN-A,
and the batch stays standing with the same paid/remaining, so no new
batch can pay Mona a second 600.00. Marking Mona pending again with
a reason is the honest undo; after that cancelling succeeds.
"""

import unittest

from labelward.store_common import StoreError
from tests.http_helper import HttpDay


class PayoutCancelPaidTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        ids = {}
        for name in ("Mona", "Karl"):
            row, _ = self.store.add_labeler(name)
            ids[name] = row["id"]
        self.statement_id = self.store.create_wage_statement(
            "2026-12-21", "2026-12-27", "EGP", "2", created_by="QA lead"
        )
        for name, hours, rate in (("Mona", "10", "60"), ("Karl", "5", "40")):
            self.store.add_wage_entry(
                self.statement_id, ids[name], hours, rate, recorded_by="QA lead"
            )

    def tearDown(self) -> None:
        self.day.close()

    def test_cancel_with_paid_line_refused_until_pending(self) -> None:
        store = self.store
        batch_id = store.create_payout_batch(
            self.statement_id, "PAY-A", "bank transfer", "QA lead"
        )
        batch = store.get_payout_batch(batch_id)
        assert batch is not None
        self.assertEqual(batch["total"], "800.00")
        lines = {line["labeler_name"]: line["id"] for line in batch["lines"]}
        store.mark_payout_paid(
            batch_id, lines["Mona"], "2026-12-28", "QA lead", "TXN-A"
        )
        batch = store.get_payout_batch(batch_id)
        assert batch is not None
        self.assertEqual(
            (batch["paid_total"], batch["remaining"]), ("600.00", "200.00")
        )

        with self.assertRaises(StoreError) as caught:
            store.cancel_payout_batch(batch_id, reason="wrong batch", actor="QA lead")
        message = str(caught.exception)
        self.assertIn("Mona", message)
        self.assertIn("TXN-A", message)
        batch = store.get_payout_batch(batch_id)
        assert batch is not None
        self.assertIsNone(batch["cancelled_at"])
        self.assertEqual(
            (batch["paid_total"], batch["remaining"]), ("600.00", "200.00")
        )

        store.mark_payout_pending(
            batch_id, lines["Mona"], reason="bank returned it", actor="QA lead"
        )
        store.cancel_payout_batch(batch_id, reason="wrong batch", actor="QA lead")
        batch = store.get_payout_batch(batch_id)
        assert batch is not None
        self.assertIsNotNone(batch["cancelled_at"])


if __name__ == "__main__":
    unittest.main()
