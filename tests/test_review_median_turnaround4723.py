"""Median review turnaround beside average and longest.

Reviewed packets take 1, 2, and 9 days, so the
median is the middle value 2.00 days while the average is
(1 + 2 + 9) / 3 = 4.00 days and the longest is 9. A pending packet
and a withdrawn 100-day packet stay out. Adding a 4-day packet makes
1, 2, 4, 9, whose median is (2 + 4) / 2 = 3.00 days. With nothing
reviewed the median is undefined, never 0. The target remains the
QA lead's declared choice; no target is invented.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class ReviewMedianTurnaroundTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\nt-1,text 1\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "review-median-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id

    def tearDown(self) -> None:
        self.day.close()

    def test_median_beside_average_and_longest(self) -> None:
        store, batch_id = self.store, self.batch_id
        empty = store.review_sla(batch_id)
        self.assertIsNone(empty["median_days"])

        store.add_review_sla_target(
            batch_id, "3", "client contract", "QA lead", "2027-02-01", "QA lead"
        )
        for reference, reviewed in (
            ("RV-1", "2027-02-03"),
            ("RV-2", "2027-02-04"),
            ("RV-9", "2027-02-11"),
        ):
            store.add_review_sla_entry(
                batch_id,
                reference,
                "2027-02-02",
                "reviewed",
                "Lina",
                "QA lead",
                reviewed_date=reviewed,
            )
        store.add_review_sla_entry(
            batch_id, "RV-P", "2027-02-02", "pending", "Lina", "QA lead"
        )
        withdrawn = store.add_review_sla_entry(
            batch_id,
            "RV-W",
            "2027-02-02",
            "reviewed",
            "Omar",
            "QA lead",
            reviewed_date="2027-05-13",
        )
        store.withdraw_review_sla_entry(batch_id, withdrawn, "sent twice", "QA lead")

        report = store.review_sla(batch_id)
        self.assertEqual(str(report["median_days"]), "2.00")
        self.assertEqual(str(report["average_days"]), "4.00")
        self.assertEqual(report["longest_days"], 9)

        status, screen = self.day.get(f"/batch/{batch_id}/review-sla")
        self.assertEqual(status, 200)
        self.assertIn("median turnaround 2.00 days", screen)
        status, printed = self.day.get(f"/batch/{batch_id}/review-sla/print")
        self.assertEqual(status, 200)
        self.assertIn(
            "<tr><td>Median turnaround (days)</td><td>2.00</td></tr>", printed
        )
        status, raw = self.day.get(f"/batch/{batch_id}/review-sla.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertEqual({row["median_days"] for row in rows}, {"2.00"})

        store.add_review_sla_entry(
            batch_id,
            "RV-4",
            "2027-02-02",
            "reviewed",
            "Omar",
            "QA lead",
            reviewed_date="2027-02-06",
        )
        report = store.review_sla(batch_id)
        self.assertEqual(str(report["median_days"]), "3.00")


if __name__ == "__main__":
    unittest.main()
