"""Payout print when statement and batch are both cancelled.

Worked example first: one labeler, 10 h x 100.00 = 1000.00 EGP,
so the copied batch total and remaining are both 1000.00. When the
pay statement is cancelled (reason "wrong week r8") and the payout
batch itself is also cancelled (reason "wrong batch r8"), the
printable sheet must name both cancellations, like the screen
does: restoring the batch alone must not read as making the copied
1000.00 payable while the statement stays cancelled.
"""

import unittest

from tests.http_helper import HttpDay


class PayoutPrintBothCancelledTest(unittest.TestCase):
    def test_print_names_statement_and_batch_cancellation(self) -> None:
        day = HttpDay()
        try:
            store = day.store
            row, _ = store.add_labeler("MonaR8")
            statement_id = store.create_wage_statement(
                "2026-12-21", "2026-12-27", "EGP", "2", created_by="QA lead"
            )
            store.add_wage_entry(
                statement_id, row["id"], "10", "100.00", recorded_by="QA lead"
            )
            batch_id = store.create_payout_batch(
                statement_id, "PAY-R8", "bank", "QA lead"
            )
            store.cancel_wage_statement(
                statement_id, reason="wrong week r8", actor="QA lead"
            )
            store.cancel_payout_batch(
                batch_id, reason="wrong batch r8", actor="QA lead"
            )
            status, page = day.get(f"/payout/{batch_id}/print")
            self.assertEqual(status, 200)
            self.assertIn("1000.00", page)
            self.assertIn("wrong batch r8", page)
            self.assertIn("wrong week r8", page)
            self.assertIn("not payable", page)
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
