"""A payout batch whose wage statement is cancelled afterwards.

Hand-calculated first: Sara5856 37.5 h x 120.00 = 4500.00 and
Omar5856 32.25 h x 95.50 = 3079.875 -> 3079.88 half-up per line, so
the statement and the copied batch total 7579.88 EGP. Paying Sara
leaves paid 4500.00, remaining 3079.88 (59.37%). Cancelling the
statement after the batch exists must name the statement cancelled
on the payout screen, printable sheet, and CSV, and marking Omar's
copied 3079.88 line paid must be refused naming the amount until
the statement is restored; restoring it makes the line payable.
"""

import unittest

from labelward.store_common import StoreError
from tests.http_helper import HttpDay


class PayoutCancelledStatementTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        ids = {}
        for name in ("Sara5856", "Omar5856"):
            row, _ = self.store.add_labeler(name)
            ids[name] = row["id"]
        self.statement_id = self.store.create_wage_statement(
            "2026-12-21", "2026-12-27", "EGP", "2", created_by="QA lead"
        )
        for name, hours, rate in (
            ("Sara5856", "37.5", "120.00"),
            ("Omar5856", "32.25", "95.50"),
        ):
            self.store.add_wage_entry(
                self.statement_id, ids[name], hours, rate, recorded_by="QA lead"
            )
        self.batch_id = self.store.create_payout_batch(
            self.statement_id, "PAY-5856", "bank", "QA lead"
        )
        batch = self.store.get_payout_batch(self.batch_id)
        assert batch is not None
        self.lines = {line["labeler_name"]: line["id"] for line in batch["lines"]}
        self.store.mark_payout_paid(
            self.batch_id, self.lines["Sara5856"], "2026-12-28", "QA lead", "TXN-S"
        )

    def tearDown(self) -> None:
        self.day.close()

    def test_cancelled_statement_blocks_and_names_copied_lines(self) -> None:
        store, day = self.store, self.day
        batch = store.get_payout_batch(self.batch_id)
        assert batch is not None
        self.assertEqual(
            (batch["total"], batch["paid_total"], batch["remaining"]),
            ("7579.88", "4500.00", "3079.88"),
        )
        self.assertEqual(batch["paid_percent"], "59.37")

        store.cancel_wage_statement(
            self.statement_id, reason="wrong week5856", actor="QA lead"
        )
        with self.assertRaises(StoreError) as caught:
            store.mark_payout_paid(
                self.batch_id,
                self.lines["Omar5856"],
                "2026-12-29",
                "QA lead",
                "TXN-O",
            )
        message = str(caught.exception)
        self.assertIn("statement", message)
        self.assertIn("cancelled", message)
        self.assertIn("wrong week5856", message)
        self.assertIn("3079.88", message)
        batch = store.get_payout_batch(self.batch_id)
        assert batch is not None
        self.assertEqual(batch["paid_total"], "4500.00")
        self.assertEqual(batch["remaining"], "3079.88")

        for path in (f"/payout/{self.batch_id}", f"/payout/{self.batch_id}/print"):
            status, page = day.get(path)
            self.assertEqual(status, 200, path)
            self.assertIn("statement is cancelled", page.lower(), path)
            self.assertIn("wrong week5856", page, path)
            self.assertIn("7579.88", page, path)
            self.assertIn("3079.88", page, path)
        status, raw, _ = day.request("GET", f"/payout/{self.batch_id}.csv")
        self.assertEqual(status, 200)
        text = raw.decode("utf-8")
        self.assertIn("Statement cancelled", text)
        self.assertIn("wrong week5856", text)
        self.assertIn("Omar5856,3079.88,EGP,pending", text)
        self.assertIn("Total,7579.88,EGP", text)
        self.assertIn("Remaining,3079.88,EGP", text)

        store.restore_wage_statement(
            self.statement_id, reason="week was right5856", actor="QA lead"
        )
        store.mark_payout_paid(
            self.batch_id, self.lines["Omar5856"], "2026-12-29", "QA lead", "TXN-O"
        )
        batch = store.get_payout_batch(self.batch_id)
        assert batch is not None
        self.assertEqual(batch["paid_total"], "7579.88")
        self.assertEqual(batch["remaining"], "0.00")
        self.assertEqual(batch["paid_percent"], "100.00")


if __name__ == "__main__":
    unittest.main()
