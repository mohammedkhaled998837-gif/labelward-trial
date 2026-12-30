"""Send-back, recall, and rework answer cannot be dated tomorrow.

Hand expectation: today is 2027-01-11 and Sara's submitted answer
is on record. Sending it back dated 2027-01-12 (the one-day typo)
is refused naming the date and the assignment stays submitted,
because the send-back already happened. Sent back today it
records; recalling it dated tomorrow is refused and it stays in
rework; recalled today it is submitted again. Sent back again
today, Sara's rework answer dated tomorrow is refused and the
assignment stays in rework; answered today it is submitted.
"""

import unittest
from datetime import date
from unittest import mock

from labelward import store_common
from labelward.import_csv import parse_csv
from labelward.store_common import StoreError
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class ReworkDatesFutureReader3Test(unittest.TestCase):
    def test_rework_dates_tomorrow_refused_today_records(self) -> None:
        day = HttpDay()
        self.addCleanup(day.close)
        store = day.store
        sara, _ = store.add_labeler("Sara")
        result = parse_csv("id,text\nt-1,one\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = store.create_batch_from_import(
            "rework-date-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        store.assign_batch(batch_id, [sara["id"]], 0)
        row = store.db.execute("SELECT id FROM assignments").fetchone()
        assert row is not None
        assignment_id = int(row["id"])

        def status() -> str:
            current = store.get_assignment(assignment_id)
            assert current is not None
            return str(current["status"])

        with mock.patch.object(store_common, "today", lambda: date(2027, 1, 11)):
            store.submit(assignment_id, [{"label": "positive"}])
            self.assertEqual(status(), "submitted")

            with self.assertRaises(StoreError) as caught:
                store.request_rework(
                    assignment_id,
                    "label swapped",
                    "QA lead",
                    recorded_date="2027-01-12",
                )
            self.assertIn("2027-01-12", str(caught.exception))
            self.assertEqual(status(), "submitted")

            store.request_rework(
                assignment_id,
                "label swapped",
                "QA lead",
                recorded_date="2027-01-11",
            )
            self.assertEqual(status(), "rework")

            with self.assertRaises(StoreError) as caught:
                store.recall_rework(
                    assignment_id, "QA lead", recorded_date="2027-01-12"
                )
            self.assertIn("2027-01-12", str(caught.exception))
            self.assertEqual(status(), "rework")

            self.assertTrue(
                store.recall_rework(
                    assignment_id, "QA lead", recorded_date="2027-01-11"
                )
            )
            self.assertEqual(status(), "submitted")

            store.request_rework(
                assignment_id,
                "label swapped",
                "QA lead",
                recorded_date="2027-01-11",
            )
            with self.assertRaises(StoreError) as caught:
                store.submit(
                    assignment_id,
                    [{"label": "negative"}],
                    recorded_date="2027-01-12",
                )
            self.assertIn("2027-01-12", str(caught.exception))
            self.assertEqual(status(), "rework")

            store.submit(
                assignment_id,
                [{"label": "negative"}],
                recorded_date="2027-01-11",
            )
            self.assertEqual(status(), "submitted")


if __name__ == "__main__":
    unittest.main()
