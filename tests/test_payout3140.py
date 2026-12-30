"""Wage payout batch from an hours statement, paid tracking.

Hand-calculated first: Sara 20 h x 50 = 1000.00, Omar 10 h x 40 =
400.00, Mona 5 h x 0 = 0.00; batch total 1400.00 EGP. Paying Sara
is paid 1000.00, remaining 400.00, 71.43%. Paying Omar is 100.00%.
Marking Omar pending again with a reason returns to 71.43%. A second
standing batch for the same statement, a cancelled or empty
statement, and a paid line without date/by/reference are refused by
name and nothing is saved. Snapshot amounts do not move when the
statement entry is corrected afterwards.
"""

import unittest

from labelward.store_common import StoreError
from tests.http_helper import HttpDay


class PayoutBatchTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.ids = {}
        for name in ("Sara", "Omar", "Mona"):
            row, _ = self.store.add_labeler(name)
            self.ids[name] = row["id"]
        self.statement_id = self.store.create_wage_statement(
            "2026-12-21", "2026-12-27", "EGP", "2", created_by="QA lead"
        )
        for name, hours, rate in (
            ("Sara", "20", "50"),
            ("Omar", "10", "40"),
            ("Mona", "5", "0"),
        ):
            self.store.add_wage_entry(
                self.statement_id,
                self.ids[name],
                hours,
                rate,
                recorded_by="QA lead",
            )

    def tearDown(self) -> None:
        self.day.close()

    def test_payout_batch_paid_tracking(self) -> None:
        store, day = self.store, self.day
        with self.assertRaises(StoreError):
            store.create_payout_batch(self.statement_id, "", "bank", "QA lead")
        batch_id = store.create_payout_batch(
            self.statement_id, "PAY-2026-52", "=bank transfer", "QA lead"
        )
        batch = store.get_payout_batch(batch_id)
        assert batch is not None
        self.assertEqual(batch["total"], "1400.00")
        self.assertEqual(batch["paid_total"], "0.00")
        self.assertEqual(batch["remaining"], "1400.00")
        self.assertEqual(batch["paid_percent"], "0.00")
        self.assertEqual(
            [(line["labeler_name"], line["amount"]) for line in batch["lines"]],
            [("Mona", "0.00"), ("Omar", "400.00"), ("Sara", "1000.00")],
        )
        with self.assertRaises(StoreError) as caught:
            store.create_payout_batch(self.statement_id, "PAY-again", "cash", "QA lead")
        self.assertIn("already has a standing payout batch", str(caught.exception))

        lines = {line["labeler_name"]: line["id"] for line in batch["lines"]}
        with self.assertRaises(StoreError):
            store.mark_payout_paid(batch_id, lines["Sara"], "", "QA lead", "TXN-1")
        store.mark_payout_paid(
            batch_id, lines["Sara"], "2026-12-28", "QA lead", "TXN-1"
        )
        batch = store.get_payout_batch(batch_id)
        assert batch is not None
        self.assertEqual(
            (batch["paid_total"], batch["remaining"], batch["paid_percent"]),
            ("1000.00", "400.00", "71.43"),
        )
        with self.assertRaises(StoreError):
            store.mark_payout_paid(
                batch_id, lines["Sara"], "2026-12-28", "QA lead", "TXN-2"
            )
        store.mark_payout_paid(
            batch_id, lines["Omar"], "2026-12-29", "QA lead", "TXN-3"
        )
        batch = store.get_payout_batch(batch_id)
        assert batch is not None
        self.assertEqual(batch["paid_percent"], "100.00")
        store.mark_payout_pending(
            batch_id, lines["Omar"], reason="bank returned it", actor="QA lead"
        )
        batch = store.get_payout_batch(batch_id)
        assert batch is not None
        self.assertEqual(
            (batch["paid_total"], batch["remaining"], batch["paid_percent"]),
            ("1000.00", "400.00", "71.43"),
        )

        # Snapshot: correcting the statement afterwards moves nothing.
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
        self.assertEqual(batch["total"], "1400.00")

        status, page = day.get(f"/payout/{batch_id}")
        self.assertEqual(status, 200)
        self.assertIn("71.43%", page)
        self.assertIn("PAY-2026-52", page)
        status, raw, _ = day.request("GET", f"/payout/{batch_id}.csv")
        self.assertEqual(status, 200)
        text = raw.decode("utf-8")
        self.assertIn("'=bank transfer", text)
        self.assertIn("Sara,1000.00,EGP,paid,2026-12-28,QA lead,TXN-1", text)
        self.assertIn("Total,1400.00,EGP", text)
        self.assertIn("Paid,1000.00,EGP,71.43%", text)
        self.assertIn("Remaining,400.00,EGP", text)

        # Sara is still paid, so cancelling is refused naming her and
        # TXN-1; marking her pending again is the honest undo.
        with self.assertRaises(StoreError) as caught:
            store.cancel_payout_batch(batch_id, reason="wrong period", actor="QA lead")
        self.assertIn("Sara", str(caught.exception))
        self.assertIn("TXN-1", str(caught.exception))
        store.mark_payout_pending(
            batch_id, lines["Sara"], reason="bank returned it", actor="QA lead"
        )
        store.cancel_payout_batch(batch_id, reason="wrong period", actor="QA lead")
        with self.assertRaises(StoreError):
            store.mark_payout_paid(
                batch_id, lines["Omar"], "2026-12-29", "QA lead", "TXN-4"
            )
        store.restore_payout_batch(batch_id, reason="period was right", actor="QA lead")
        batch = store.get_payout_batch(batch_id)
        assert batch is not None
        self.assertIsNone(batch["cancelled_at"])

    def test_empty_and_cancelled_statement_refused(self) -> None:
        store = self.store
        empty_id = store.create_wage_statement(
            "2027-01-04", "2027-01-10", "EGP", "2", created_by="QA lead"
        )
        with self.assertRaises(StoreError) as caught:
            store.create_payout_batch(empty_id, "PAY-empty", "cash", "QA lead")
        self.assertIn("no active entries", str(caught.exception))
        store.cancel_wage_statement(
            self.statement_id, reason="superseded", actor="QA lead"
        )
        with self.assertRaises(StoreError) as caught:
            store.create_payout_batch(self.statement_id, "PAY-x", "cash", "QA lead")
        self.assertIn("cancelled", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
