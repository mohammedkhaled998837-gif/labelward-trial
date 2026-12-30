"""A cancelled payout batch with paid lines blocks a new batch.

Hand-calculated first: Sara 20 h x 50 = 1000.00, Omar 10 h x 40 =
400.00, batch total 1400.00 EGP. Paying Sara is paid 1000.00,
remaining 400.00, 71.43%. Correcting Sara to 21 h afterwards makes
the statement 1450.00 while the batch snapshot stays 1400.00.
Cancelling a batch with a paid line is refused, so this state can
only come from an old database; the test writes it directly, as a
legacy file would hold it. Creating a new batch then must be
refused by name: Sara was already paid 1000.00 (TXN-1) in the cancelled batch,
so a fresh batch would let her be paid 1050.00 again, 2050.00 in
all against 1050.00 owed. Restoring the cancelled batch is the way
back; restoring, marking Sara pending with a reason (the money
really came back), cancelling again, then a new batch is allowed.
"""

import unittest

from labelward.store_common import StoreError
from tests.http_helper import HttpDay


class CancelledPaidBatchTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.ids = {}
        for name in ("Sara", "Omar"):
            row, _ = self.store.add_labeler(name)
            self.ids[name] = row["id"]
        self.statement_id = self.store.create_wage_statement(
            "2026-12-21", "2026-12-27", "EGP", "2", created_by="QA lead"
        )
        for name, hours, rate in (("Sara", "20", "50"), ("Omar", "10", "40")):
            self.store.add_wage_entry(
                self.statement_id,
                self.ids[name],
                hours,
                rate,
                recorded_by="QA lead",
            )

    def tearDown(self) -> None:
        self.day.close()

    def test_cancelled_batch_with_paid_line_blocks_new_batch(self) -> None:
        store = self.store
        batch_id = store.create_payout_batch(
            self.statement_id, "PAY-1", "bank transfer", "QA lead"
        )
        batch = store.get_payout_batch(batch_id)
        assert batch is not None
        self.assertEqual(batch["total"], "1400.00")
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
        self.assertIn("TXN-1", str(caught.exception))

        statement = store.get_wage_statement(self.statement_id)
        assert statement is not None
        sara_entry = next(
            e for e in statement["entries"] if e["labeler_name"] == "Sara"
        )
        store.correct_wage_entry(
            self.statement_id,
            sara_entry["id"],
            "21",
            "50",
            reason="late timesheet",
            actor="QA lead",
        )
        batch = store.get_payout_batch(batch_id)
        assert batch is not None
        self.assertEqual(
            (batch["total"], batch["paid_total"], batch["remaining"]),
            ("1400.00", "1000.00", "400.00"),
        )

        # Legacy state written directly: cancelling through the store
        # is refused while Sara's line is paid, so only an old
        # database can hold a cancelled batch with a paid line.
        with self.assertRaises(StoreError):
            store.cancel_payout_batch(batch_id, reason="wrong period", actor="QA lead")
        store.db.execute(
            "UPDATE payout_batches SET cancelled_at = ?, "
            "cancelled_by = ?, cancel_reason = ? WHERE id = ?",
            ("2026-12-28T00:00:00+00:00", "QA lead", "wrong period", batch_id),
        )
        store.db.commit()
        with self.assertRaises(StoreError) as caught:
            store.create_payout_batch(
                self.statement_id, "PAY-2", "bank transfer", "QA lead"
            )
        message = str(caught.exception)
        self.assertIn("Sara", message)
        self.assertIn("1000.00", message)
        self.assertIn("TXN-1", message)
        self.assertIn("PAY-1", message)
        self.assertEqual(len(store.list_payout_batches(self.statement_id)), 1)

        # The way back: restore, record that the money came back,
        # cancel again, and only then a new batch may be created.
        store.restore_payout_batch(batch_id, reason="period was right", actor="QA lead")
        store.mark_payout_pending(
            batch_id, lines["Sara"], reason="bank returned it", actor="QA lead"
        )
        store.cancel_payout_batch(batch_id, reason="wrong period", actor="QA lead")
        new_id = store.create_payout_batch(
            self.statement_id, "PAY-2", "bank transfer", "QA lead"
        )
        new_batch = store.get_payout_batch(new_id)
        assert new_batch is not None
        self.assertEqual(new_batch["total"], "1450.00")
        self.assertEqual(
            [(line["labeler_name"], line["amount"]) for line in new_batch["lines"]],
            [("Omar", "400.00"), ("Sara", "1050.00")],
        )


if __name__ == "__main__":
    unittest.main()
