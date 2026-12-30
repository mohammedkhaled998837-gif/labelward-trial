"""Median days to address client feedback, beside the addressed share.

Hand-calculated first: feedback received 2027-01-10 and addressed
2027-01-11, 2027-01-13, 2027-01-20 took 1, 3, and 10 days, so the
median is 3.00 days beside addressed share 3/4 = 75.00% (one item
still open). A fourth addressed item on 2027-01-14 took 4 days, so
1, 3, 4, 10 has median (3 + 4) / 2 = 3.50. Withdrawing the 10-day
item leaves 1, 3, 4, median 3.00. Nothing addressed yet is
undefined, never 0, and no response deadline is invented.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class FeedbackMedianDaysTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\nt-1,one\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "feedback-median", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id

    def tearDown(self) -> None:
        self.day.close()

    def add(self, reference: str, state: str, addressed_date: str = "") -> int:
        kw = {}
        if state == "addressed":
            kw = {
                "addressed_date": addressed_date,
                "addressed_by": "Sara",
                "response": "fixed",
            }
        return int(
            self.store.add_client_feedback(
                self.batch_id,
                reference,
                "2027-01-10",
                f"summary for {reference}",
                "major",
                state,
                "QA lead",
                **kw,
            )
        )

    def test_median_days_beside_addressed_share(self) -> None:
        store, day, batch_id = self.store, self.day, self.batch_id
        empty = store.client_feedback(batch_id)
        self.assertIsNone(empty["median_days_to_address"])

        self.add("CF-1", "addressed", "2027-01-11")
        self.add("CF-2", "addressed", "2027-01-13")
        slow = self.add("CF-3", "addressed", "2027-01-20")
        self.add("CF-4", "open")
        report = store.client_feedback(batch_id)
        self.assertEqual(str(report["percent_addressed"]), "75.00")
        self.assertEqual(str(report["median_days_to_address"]), "3.00")

        self.add("CF-5", "addressed", "2027-01-14")
        report = store.client_feedback(batch_id)
        self.assertEqual(str(report["median_days_to_address"]), "3.50")

        store.withdraw_client_feedback(batch_id, slow, "duplicate", "QA lead")
        report = store.client_feedback(batch_id)
        self.assertEqual(str(report["median_days_to_address"]), "3.00")

        status, page = day.get(f"/batch/{batch_id}/client-feedback")
        self.assertEqual(status, 200)
        self.assertIn("median days to address 3.00", page)
        status, printed = day.get(f"/batch/{batch_id}/client-feedback/print")
        self.assertEqual(status, 200)
        self.assertIn("median days to address 3.00", printed)
        status, raw = day.get(f"/batch/{batch_id}/client-feedback.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertEqual({r["median_days_to_address"] for r in rows}, {"3.00"})


if __name__ == "__main__":
    unittest.main()
