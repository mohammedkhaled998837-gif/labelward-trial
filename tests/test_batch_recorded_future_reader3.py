"""A batch imported today cannot be recorded tomorrow (real-day).

Hand expectation: today is 2027-01-31, the last day of January, and
a file from another program is being imported. The import screen
says month reports count the batch in its recorded date's month, so
recording it 2027-02-01 (the one-day typo) would move the whole
batch into February. That import is refused naming the date and no
batch is created, because importing already happened today. The
same file recorded today 2027-01-31 imports exactly one batch with
that recorded date.
"""

import unittest
from datetime import date
from unittest import mock

from labelward import store_common
from labelward.importers import parse_csv
from labelward.store_common import StoreError
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class BatchRecordedFutureTest(unittest.TestCase):
    def test_batch_recorded_tomorrow_refused_today_imports(self) -> None:
        day = HttpDay()
        try:
            store = day.store
            raw = "id,text\n1,alpha one\n2,alpha two\n"
            with mock.patch.object(store_common, "today", lambda: date(2027, 1, 31)):
                with self.assertRaises(StoreError) as caught:
                    store.create_batch_from_import(
                        "January work",
                        "classification",
                        LABELS,
                        "csv",
                        parse_csv(raw, LABELS),
                        recorded_date="2027-02-01",
                    )
                self.assertIn("2027-02-01", str(caught.exception))
                self.assertEqual(store.list_batches(), [])

                batch_id, _ = store.create_batch_from_import(
                    "January work",
                    "classification",
                    LABELS,
                    "csv",
                    parse_csv(raw, LABELS),
                    recorded_date="2027-01-31",
                )
                batches = store.list_batches()
                self.assertEqual(len(batches), 1)
                self.assertEqual(batches[0]["id"], batch_id)
                self.assertEqual(batches[0]["recorded_date"], "2027-01-31")
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
