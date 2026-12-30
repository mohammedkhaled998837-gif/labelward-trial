"""A review target judges only packets ready on/after it takes
effect (real-day, month closing).

Hand expectation first. Target 5 days effective 2027-01-01.
JAN-1 ready 2027-01-10, reviewed 2027-01-13: 3 days, within the
5-day target in effect when it became ready. On 2027-01-15 the
lead declares a tighter 2-day target effective 2027-02-01.
Declaring it must not re-judge January: JAN-1 stays within,
within 1, over 0, share 100.00%. FEB-1 ready 2027-02-02,
reviewed 2027-02-05: 3 days, over the 2-day target now in
effect. Then within 1, over 1 named FEB-1, share 50.00%, and
the CSV carries each packet's judged target (5 for JAN-1, 2
for FEB-1).
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class ReviewSlaTargetEffectiveTest(unittest.TestCase):
    def test_future_target_does_not_rejudge_earlier_packet(self) -> None:
        day = HttpDay()
        try:
            store = day.store
            result = parse_csv("id,text\nt-1,msg one\n", LABELS)
            self.assertFalse(result["errors"])
            batch_id, _ = store.create_batch_from_import(
                "sla-batch", "classification", LABELS, "csv", result
            )
            store.add_review_sla_target(
                batch_id, "5", "contract", "QA lead", "2027-01-01", "QA lead"
            )
            store.add_review_sla_entry(
                batch_id,
                "JAN-1",
                "2027-01-10",
                "reviewed",
                "Lina",
                "QA lead",
                reviewed_date="2027-01-13",
            )
            store.add_review_sla_target(
                batch_id,
                "2",
                "tighter from February",
                "QA lead",
                "2027-02-01",
                "QA lead",
            )
            report = store.review_sla(batch_id)
            self.assertEqual(
                [(e["reference"], e["verdict"]) for e in report["entries"]],
                [("JAN-1", "within target")],
            )
            self.assertEqual((report["within"], report["over"]), (1, 0))
            self.assertEqual(str(report["percent_within"]), "100.00")

            store.add_review_sla_entry(
                batch_id,
                "FEB-1",
                "2027-02-02",
                "reviewed",
                "Omar",
                "QA lead",
                reviewed_date="2027-02-05",
            )
            report = store.review_sla(batch_id)
            self.assertEqual(
                [(e["reference"], e["verdict"]) for e in report["entries"]],
                [("JAN-1", "within target"), ("FEB-1", "over target")],
            )
            self.assertEqual((report["within"], report["over"]), (1, 1))
            self.assertEqual(report["over_references"], ["FEB-1"])
            self.assertEqual(str(report["percent_within"]), "50.00")
            rows = list(csv.DictReader(io.StringIO(store.review_sla_csv(batch_id))))
            self.assertEqual(
                {r["reference"]: r["target_days"] for r in rows},
                {"JAN-1": "5", "FEB-1": "2"},
            )
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
