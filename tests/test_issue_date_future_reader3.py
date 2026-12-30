"""A period cannot be issued tomorrow (real-day, month closing).

Hand expectation: today is 2027-02-01 and January 2027 is being
closed. Issuing it with issue date 2027-02-02 (the one-day typo)
is refused naming the date, and nothing is issued, because issuing
already happened. The same month issued today 2027-02-01 records
exactly one issued version.
"""

import unittest
from datetime import date
from unittest import mock

from labelward import store_common
from labelward.store_common import StoreError
from tests.http_helper import HttpDay


class IssueDateFutureTest(unittest.TestCase):
    def test_issue_tomorrow_refused_today_records(self) -> None:
        day = HttpDay()
        try:
            store = day.store
            store.set_fiscal_start_month(1, actor="Lead")
            with mock.patch.object(store_common, "today", lambda: date(2027, 2, 1)):
                with self.assertRaises(StoreError) as caught:
                    store.issue_period(
                        "month",
                        "2027-01",
                        issuer="Lead",
                        issued_date="2027-02-02",
                        note="close",
                    )
                self.assertIn("2027-02-02", str(caught.exception))
                self.assertEqual(store.list_issued_periods(), [])

                store.issue_period(
                    "month",
                    "2027-01",
                    issuer="Lead",
                    issued_date="2027-02-01",
                    note="close",
                )
                self.assertEqual(len(store.list_issued_periods()), 1)
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
