"""Payment money audit: overpay, partial, correction after payment.

Hand-calculated first (EGP, 2 places, half-up per line):
Amira 7.5 h x 33.333 = 249.9975 -> 250.00;
Bilal 3.25 h x 41.17 = 133.8025 -> 133.80;
Carmen 2 h x 10.005 = 20.01.
Batch total 250.00 + 133.80 + 20.01 = 403.81.
Paying Amira only: paid 250.00, remaining 153.81 (61.91%).
Paying Amira again, a second batch, and cancelling the batch with
her paid line are each refused naming the money at stake, and
nothing changes. Correcting Amira to 7 h (7 x 33.333 = 233.331
-> 233.33) and Bilal to 4 h (4 x 41.17 = 164.68) after Amira was
paid makes the statement 233.33 + 164.68 + 20.01 = 418.02 while
the copied batch stays 403.81, a difference of 14.21 that the
screen, the printable sheet, and the CSV must all name, so paying
the copied remainder (paid 403.81, remaining 0.00) never reads as
settling the corrected statement.
"""

import unittest

from labelward.store_common import StoreError
from tests.http_helper import HttpDay


class PaymentAudit5795Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        ids = {}
        for name in ("Amira", "Bilal", "Carmen"):
            row, _ = self.store.add_labeler(name)
            ids[name] = row["id"]
        self.statement_id = self.store.create_wage_statement(
            "2026-12-21", "2026-12-27", "EGP", "2", created_by="Lead"
        )
        for name, hours, rate in (
            ("Amira", "7.5", "33.333"),
            ("Bilal", "3.25", "41.17"),
            ("Carmen", "2", "10.005"),
        ):
            self.store.add_wage_entry(
                self.statement_id, ids[name], hours, rate, recorded_by="Lead"
            )
        self.batch_id = self.store.create_payout_batch(
            self.statement_id, "PAY-5795", "bank", "Lead"
        )
        batch = self.store.get_payout_batch(self.batch_id)
        assert batch is not None
        self.lines = {line["labeler_name"]: line["id"] for line in batch["lines"]}

    def tearDown(self) -> None:
        self.day.close()

    def surfaces(self) -> tuple[str, str, str]:
        status, screen = self.day.get(f"/payout/{self.batch_id}")
        self.assertEqual(status, 200)
        status, printed = self.day.get(f"/payout/{self.batch_id}/print")
        self.assertEqual(status, 200)
        status, raw, _ = self.day.request("GET", f"/payout/{self.batch_id}.csv")
        self.assertEqual(status, 200)
        return screen, printed, raw.decode("utf-8")

    def test_overpay_partial_and_correction_after_payment(self) -> None:
        store = self.store
        batch = store.get_payout_batch(self.batch_id)
        assert batch is not None
        self.assertEqual(
            (batch["total"], batch["paid_total"], batch["remaining"]),
            ("403.81", "0.00", "403.81"),
        )
        for surface in self.surfaces():
            self.assertIn("403.81", surface)
            self.assertNotIn("418.02", surface)

        store.mark_payout_paid(
            self.batch_id, self.lines["Amira"], "2026-12-28", "Lead", "TXN-A1"
        )
        batch = store.get_payout_batch(self.batch_id)
        assert batch is not None
        self.assertEqual(
            (batch["paid_total"], batch["remaining"], batch["paid_percent"]),
            ("250.00", "153.81", "61.91"),
        )
        for surface in self.surfaces():
            self.assertIn("250.00", surface)
            self.assertIn("153.81", surface)

        with self.assertRaises(StoreError) as caught:
            store.mark_payout_paid(
                self.batch_id, self.lines["Amira"], "2026-12-28", "Lead", "TXN-DUP"
            )
        self.assertIn("Amira is already marked paid (TXN-A1)", str(caught.exception))
        self.assertIn("250.00 EGP", str(caught.exception))

        with self.assertRaises(StoreError) as caught:
            store.create_payout_batch(self.statement_id, "PAY-DUP", "cash", "Lead")
        self.assertIn("already has a standing payout batch", str(caught.exception))
        self.assertIn("403.81 EGP", str(caught.exception))
        self.assertIn("250.00", str(caught.exception))
        self.assertIn("153.81", str(caught.exception))

        with self.assertRaises(StoreError) as caught:
            store.cancel_payout_batch(self.batch_id, reason="redo", actor="Lead")
        self.assertIn("Amira", str(caught.exception))
        self.assertIn("250.00 EGP", str(caught.exception))

        batch = store.get_payout_batch(self.batch_id)
        assert batch is not None
        self.assertEqual(
            (batch["total"], batch["paid_total"], batch["remaining"]),
            ("403.81", "250.00", "153.81"),
        )

        statement = store.get_wage_statement(self.statement_id)
        assert statement is not None
        entries = {e["labeler_name"]: e["id"] for e in statement["entries"]}
        store.correct_wage_entry(
            self.statement_id,
            entries["Amira"],
            "7",
            "33.333",
            reason="timesheet fix",
            actor="Lead",
        )
        store.correct_wage_entry(
            self.statement_id,
            entries["Bilal"],
            "4",
            "41.17",
            reason="late hours",
            actor="Lead",
        )
        statement = store.get_wage_statement(self.statement_id)
        assert statement is not None
        self.assertEqual(statement["total_pay"], "418.02")
        batch = store.get_payout_batch(self.batch_id)
        assert batch is not None
        self.assertEqual(
            (batch["total"], batch["paid_total"], batch["remaining"]),
            ("403.81", "250.00", "153.81"),
        )
        for surface in self.surfaces():
            self.assertIn("418.02", surface)
            self.assertIn("14.21", surface)
            self.assertIn("153.81", surface)

        store.mark_payout_paid(
            self.batch_id, self.lines["Bilal"], "2026-12-29", "Lead", "TXN-B1"
        )
        store.mark_payout_paid(
            self.batch_id, self.lines["Carmen"], "2026-12-29", "Lead", "TXN-C1"
        )
        batch = store.get_payout_batch(self.batch_id)
        assert batch is not None
        self.assertEqual(
            (batch["paid_total"], batch["remaining"], batch["paid_percent"]),
            ("403.81", "0.00", "100.00"),
        )
        for surface in self.surfaces():
            self.assertIn("418.02", surface)
            self.assertIn("14.21", surface)


if __name__ == "__main__":
    unittest.main()
