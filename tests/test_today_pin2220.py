"""One-place today pin for the suite (sheet wd2220).

Worked example first: Sara 10 h x 20 = 200.00 EGP. Under the
suite pin (entry date 2030-01-01) a wage period ending
2026-12-31 paid on 2027-01-15 is an actual event in the past,
so it stands: paid total 200.00, remaining 0.00. With the pin
cleared, paying tomorrow (the real entry date plus one day) is
refused by name and nothing is saved: paid total stays 0.00,
remaining stays 200.00. An explicit moment still converts in
the user's timezone; the pin only stands in for the real clock.
"""

import datetime
import unittest
from unittest import mock
from zoneinfo import ZoneInfo

from labelward import store_common
from labelward.store_common import StoreError, entry_date
from tests import PINNED_TODAY
from tests.http_helper import HttpDay


class TodayPin2220Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.row, _ = self.store.add_labeler("Sara")

    def tearDown(self) -> None:
        self.day.close()

    def _batch(self, start: str, end: str, reference: str) -> tuple[int, int]:
        statement_id = self.store.create_wage_statement(
            start, end, "EGP", "2", created_by="QA lead"
        )
        self.store.add_wage_entry(
            statement_id, self.row["id"], "10", "20", recorded_by="QA lead"
        )
        batch_id = self.store.create_payout_batch(
            statement_id, reference, "bank", "QA lead"
        )
        batch = self.store.get_payout_batch(batch_id)
        assert batch is not None
        return batch_id, batch["lines"][0]["id"]

    def test_pinned_2027_paid_date_accepted(self) -> None:
        self.assertEqual(entry_date(), PINNED_TODAY.isoformat())
        self.assertEqual(PINNED_TODAY.isoformat(), "2030-01-01")
        moment = datetime.datetime(2026, 12, 31, 22, tzinfo=datetime.timezone.utc)
        self.assertEqual(entry_date(moment, ZoneInfo("Africa/Cairo")), "2027-01-01")
        batch_id, line_id = self._batch("2026-12-01", "2026-12-31", "PAY-PIN2220")
        self.store.mark_payout_paid(
            batch_id, line_id, "2027-01-15", "QA lead", "TXN-PIN2220"
        )
        batch = self.store.get_payout_batch(batch_id)
        assert batch is not None
        self.assertEqual((batch["paid_total"], batch["remaining"]), ("200.00", "0.00"))
        self.assertEqual(batch["lines"][0]["paid_on"], "2027-01-15")

    def test_real_tomorrow_paid_date_refused(self) -> None:
        real_today = mock.patch.object(store_common, "today", datetime.date.today)
        real_today.start()
        self.addCleanup(real_today.stop)
        today = datetime.date.fromisoformat(entry_date())
        tomorrow = (today + datetime.timedelta(days=1)).isoformat()
        batch_id, line_id = self._batch(
            (today - datetime.timedelta(days=30)).isoformat(),
            today.isoformat(),
            "PAY-REAL2220",
        )
        with self.assertRaises(StoreError) as caught:
            self.store.mark_payout_paid(
                batch_id, line_id, tomorrow, "QA lead", "TXN-REAL2220"
            )
        message = str(caught.exception)
        self.assertIn(tomorrow, message)
        self.assertIn("future", message)
        self.assertIn("nothing was saved", message)
        batch = self.store.get_payout_batch(batch_id)
        assert batch is not None
        self.assertEqual((batch["paid_total"], batch["remaining"]), ("0.00", "200.00"))
        self.assertEqual(batch["lines"][0]["status"], "pending")


if __name__ == "__main__":
    unittest.main()
