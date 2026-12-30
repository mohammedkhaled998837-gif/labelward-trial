"""A reviewed packet cannot be reviewed tomorrow (real-day).

Hand expectation: today is 2027-01-11. Packet JAN-1 ready
2027-01-10 and marked reviewed on 2027-01-12 (the one-day typo)
is refused naming the date, and nothing is saved, because a
review already happened. The same packet reviewed today
2027-01-11 records: 1 day turnaround. A pending packet ready
tomorrow 2027-01-12 still records, because its ready date is
the plan, not a thing that already happened.
"""

import unittest
from datetime import date
from unittest import mock

from labelward import store_common
from labelward.import_csv import parse_csv
from labelward.store_common import StoreError
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class ReviewSlaReviewedFutureTest(unittest.TestCase):
    def test_reviewed_tomorrow_refused_pending_plan_free(self) -> None:
        day = HttpDay()
        try:
            store = day.store
            result = parse_csv("id,text\nt-1,msg one\n", LABELS)
            self.assertFalse(result["errors"])
            batch_id, _ = store.create_batch_from_import(
                "sla-future-batch", "classification", LABELS, "csv", result
            )
            with mock.patch.object(store_common, "today", lambda: date(2027, 1, 11)):
                with self.assertRaises(StoreError) as caught:
                    store.add_review_sla_entry(
                        batch_id,
                        "JAN-1",
                        "2027-01-10",
                        "reviewed",
                        "Lina",
                        "QA lead",
                        reviewed_date="2027-01-12",
                    )
                self.assertIn("2027-01-12", str(caught.exception))
                self.assertEqual(store.review_sla(batch_id)["entries"], [])

                store.add_review_sla_entry(
                    batch_id,
                    "JAN-1",
                    "2027-01-10",
                    "reviewed",
                    "Lina",
                    "QA lead",
                    reviewed_date="2027-01-11",
                )
                store.add_review_sla_entry(
                    batch_id,
                    "JAN-2",
                    "2027-01-12",
                    "pending",
                    "Omar",
                    "QA lead",
                )
            entries = store.review_sla(batch_id)["entries"]
            self.assertEqual(
                [(e["reference"], e["state"]) for e in entries],
                [("JAN-1", "reviewed"), ("JAN-2", "pending")],
            )
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
