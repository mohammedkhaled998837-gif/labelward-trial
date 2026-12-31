"""Q-b (sheet5779): a future wage period must not be paid today.

Expected figure: Sara 10 h x 20 = 200.00 EGP for 2027-02-01..28.
Paying on 2026-12-30 (before the period even starts) and on
2027-02-15 (before the period ends, so later hours would be missed)
are both refused by name and nothing is saved; paying on the period
end 2027-02-28 is also refused while that date is still in the
future (sheet5890), so paid_total stays 0.00, remaining 200.00.
Entering the future statement itself stays allowed (data entry);
finalizing it by payment is what is refused.
"""

import datetime
import unittest
from unittest import mock

from labelward import store_common
from labelward.store_common import StoreError
from tests.http_helper import HttpDay


class WageFuturePeriodTest(unittest.TestCase):
    def setUp(self) -> None:
        # This test is about a period that has not ended yet, so it runs
        # on a day inside it, not on the suite's pinned day.
        inside = mock.patch.object(
            store_common, "today", lambda: datetime.date(2027, 2, 16)
        )
        inside.start()
        self.addCleanup(inside.stop)
        self.day = HttpDay()
        self.store = self.day.store
        row, _ = self.store.add_labeler("Sara")
        self.statement_id = self.store.create_wage_statement(
            "2027-02-01", "2027-02-28", "EGP", "2", created_by="QA lead"
        )
        self.store.add_wage_entry(
            self.statement_id, row["id"], "10", "20", recorded_by="QA lead"
        )
        self.batch_id = self.store.create_payout_batch(
            self.statement_id, "PAY-FUTURE", "bank", "QA lead"
        )
        batch = self.store.get_payout_batch(self.batch_id)
        assert batch is not None
        self.line_id = batch["lines"][0]["id"]

    def tearDown(self) -> None:
        self.day.close()

    def test_paying_before_period_end_refused(self) -> None:
        for paid_on in ("2026-12-30", "2027-02-15"):
            with self.assertRaises(StoreError) as caught:
                self.store.mark_payout_paid(
                    self.batch_id, self.line_id, paid_on, "QA lead", "TXN-F"
                )
            message = str(caught.exception)
            self.assertIn(paid_on, message)
            self.assertIn("2027-02-01", message)
            self.assertIn("2027-02-28", message)
            self.assertIn("nothing was saved", message)
        batch = self.store.get_payout_batch(self.batch_id)
        assert batch is not None
        self.assertEqual((batch["paid_total"], batch["remaining"]), ("0.00", "200.00"))
        with self.assertRaises(StoreError) as caught:
            self.store.mark_payout_paid(
                self.batch_id, self.line_id, "2027-02-28", "QA lead", "TXN-F"
            )
        self.assertIn("future", str(caught.exception))
        batch = self.store.get_payout_batch(self.batch_id)
        assert batch is not None
        self.assertEqual((batch["paid_total"], batch["remaining"]), ("0.00", "200.00"))


if __name__ == "__main__":
    unittest.main()
