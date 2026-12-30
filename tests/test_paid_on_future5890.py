"""Paid date in the future is refused (sheet5890).

Expected figures first: Sara 10 h x 20 = 200.00 EGP for
2026-12-01..2026-12-28. Marking the line paid tomorrow (the entry
date plus one day) is refused by name and nothing is saved, so the
paid total stays 0.00 and remaining stays 200.00. Marking it paid
today succeeds: paid total 200.00, remaining 0.00.
"""

import datetime
import unittest
from unittest import mock

from labelward import store_common
from labelward.store_common import StoreError, entry_date
from tests.http_helper import HttpDay


class PaidOnFutureTest(unittest.TestCase):
    def setUp(self) -> None:
        # Real today, not the suite pin: this test's dates are
        # relative to the real day (tomorrow must be refused).
        real_today = mock.patch.object(store_common, "today", datetime.date.today)
        real_today.start()
        self.addCleanup(real_today.stop)
        self.day = HttpDay()
        self.store = self.day.store
        row, _ = self.store.add_labeler("Sara")
        self.statement_id = self.store.create_wage_statement(
            "2026-12-01", "2026-12-28", "EGP", "2", created_by="QA lead"
        )
        self.store.add_wage_entry(
            self.statement_id, row["id"], "10", "20", recorded_by="QA lead"
        )
        self.batch_id = self.store.create_payout_batch(
            self.statement_id, "PAY-FUTURE5890", "bank", "QA lead"
        )
        batch = self.store.get_payout_batch(self.batch_id)
        assert batch is not None
        self.line_id = batch["lines"][0]["id"]

    def tearDown(self) -> None:
        self.day.close()

    def test_paid_tomorrow_refused_paid_today_succeeds(self) -> None:
        today = datetime.date.fromisoformat(entry_date())
        tomorrow = (today + datetime.timedelta(days=1)).isoformat()
        with self.assertRaises(StoreError) as caught:
            self.store.mark_payout_paid(
                self.batch_id, self.line_id, tomorrow, "QA lead", "TXN-5890"
            )
        message = str(caught.exception)
        self.assertIn(tomorrow, message)
        self.assertIn("future", message)
        self.assertIn("nothing was saved", message)
        batch = self.store.get_payout_batch(self.batch_id)
        assert batch is not None
        self.assertEqual((batch["paid_total"], batch["remaining"]), ("0.00", "200.00"))
        self.assertEqual(batch["lines"][0]["status"], "pending")
        self.store.mark_payout_paid(
            self.batch_id, self.line_id, today.isoformat(), "QA lead", "TXN-5890"
        )
        batch = self.store.get_payout_batch(self.batch_id)
        assert batch is not None
        self.assertEqual((batch["paid_total"], batch["remaining"]), ("200.00", "0.00"))


if __name__ == "__main__":
    unittest.main()
