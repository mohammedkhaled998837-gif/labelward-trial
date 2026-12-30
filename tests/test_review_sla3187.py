"""Review turnaround against a target the QA lead declares.

Hand-calculated first: target 3 days effective 2027-02-01.
Packets: =RV-1 ready 2027-02-02 reviewed 2027-02-04 is 2 days,
within; RV-2 ready 2027-02-02 reviewed 2027-02-06 is 4 days, over;
RV-3 ready 2027-02-03 still pending. Reviewed 2, pending 1 named
RV-3, within 1, over 1 named RV-2, share within 50.00%, average
(2+4)/2 = 3.00 days, longest 4. Correcting RV-3 to reviewed
2027-02-05 (2 days): reviewed 3, pending 0, within 2, share
66.67%, average 8/3 = 2.67. Withdrawing RV-2: reviewed 2, within
2, share 100.00%, average 2.00; restoring brings 66.67% back.
With no target recorded, or nothing reviewed yet, the share is
undefined, never 0. The target is the leader's own decision with
its basis named; nothing is preselected or invented.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from labelward.store_common import StoreError
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class ReviewSlaTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        rows = "\n".join(f"t-{i},text {i}" for i in range(1, 7))
        result = parse_csv(f"id,text\n{rows}\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "review-sla-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id

    def tearDown(self) -> None:
        self.day.close()

    def test_turnaround_against_leader_target(self) -> None:
        store, day, batch_id = self.store, self.day, self.batch_id
        empty = store.review_sla(batch_id)
        self.assertIsNone(empty["target_days"])
        self.assertIsNone(empty["percent_within"])
        self.assertIsNone(empty["average_days"])

        store.add_review_sla_target(
            batch_id,
            "3",
            "client contract review clause",
            "QA lead",
            "2027-02-01",
            "QA lead",
        )
        store.add_review_sla_entry(
            batch_id,
            "=RV-1",
            "2027-02-02",
            "reviewed",
            "Lina",
            "QA lead",
            reviewed_date="2027-02-04",
        )
        rv2 = store.add_review_sla_entry(
            batch_id,
            "RV-2",
            "2027-02-02",
            "reviewed",
            "Omar",
            "QA lead",
            reviewed_date="2027-02-06",
        )
        rv3 = store.add_review_sla_entry(
            batch_id, "RV-3", "2027-02-03", "pending", "Lina", "QA lead"
        )
        report = store.review_sla(batch_id)
        self.assertEqual(report["target_days"], 3)
        self.assertEqual((report["reviewed"], report["pending"]), (2, 1))
        self.assertEqual(report["pending_references"], ["RV-3"])
        self.assertEqual((report["within"], report["over"]), (1, 1))
        self.assertEqual(report["over_references"], ["RV-2"])
        self.assertEqual(str(report["percent_within"]), "50.00")
        self.assertEqual(str(report["average_days"]), "3.00")
        self.assertEqual(report["longest_days"], 4)

        store.correct_review_sla_entry(
            batch_id,
            rv3,
            "RV-3",
            "2027-02-03",
            "reviewed",
            "Lina",
            "review finished",
            "QA lead",
            reviewed_date="2027-02-05",
        )
        report = store.review_sla(batch_id)
        self.assertEqual((report["reviewed"], report["pending"]), (3, 0))
        self.assertEqual(report["within"], 2)
        self.assertEqual(str(report["percent_within"]), "66.67")
        self.assertEqual(str(report["average_days"]), "2.67")

        store.withdraw_review_sla_entry(batch_id, rv2, "packet sent twice", "QA lead")
        report = store.review_sla(batch_id)
        self.assertEqual((report["reviewed"], report["within"]), (2, 2))
        self.assertEqual(str(report["percent_within"]), "100.00")
        self.assertEqual(str(report["average_days"]), "2.00")
        store.restore_review_sla_entry(batch_id, rv2, "it stands", "QA lead")
        report = store.review_sla(batch_id)
        self.assertEqual(str(report["percent_within"]), "66.67")

        status, page = day.get(f"/batch/{batch_id}/review-sla")
        self.assertEqual(status, 200)
        self.assertIn("Review turnaround", page)
        self.assertIn("66.67%", page)
        self.assertIn("RV-2", page)
        self.assertNotIn('value="reviewed" selected', page)
        self.assertNotIn('value="pending" selected', page)
        status, batch_page = day.get(f"/batch/{batch_id}")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{batch_id}/review-sla", batch_page)

        status, raw = day.get(f"/batch/{batch_id}/review-sla.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertEqual({r["percent_within"] for r in rows}, {"66.67"})
        self.assertEqual({r["target_days"] for r in rows}, {"3"})
        self.assertIn("'=RV-1", {r["reference"] for r in rows})

    def test_refusals_name_the_problem_and_save_nothing(self) -> None:
        store, batch_id = self.store, self.batch_id
        bad_targets = [
            ("", "basis", "QA lead", "2027-02-01"),
            ("0", "basis", "QA lead", "2027-02-01"),
            ("-2", "basis", "QA lead", "2027-02-01"),
            ("2.5", "basis", "QA lead", "2027-02-01"),
            ("three", "basis", "QA lead", "2027-02-01"),
            ("3", "", "QA lead", "2027-02-01"),
            ("3", "basis", "", "2027-02-01"),
            ("3", "basis", "QA lead", ""),
        ]
        for days, basis, decided, effective in bad_targets:
            with self.assertRaises(StoreError, msg=(days, basis)):
                store.add_review_sla_target(
                    batch_id, days, basis, decided, effective, "QA lead"
                )
        target = store.add_review_sla_target(
            batch_id, "3", "client contract", "QA lead", "2027-02-01", "QA lead"
        )
        store.add_review_sla_entry(
            batch_id,
            "RV-1",
            "2027-02-02",
            "reviewed",
            "Lina",
            "QA lead",
            reviewed_date="2027-02-04",
        )
        bad_entries = [
            ("rv-1", "2027-02-02", "pending", "Lina", {}),
            ("", "2027-02-02", "pending", "Lina", {}),
            ("RV-9", "", "pending", "Lina", {}),
            ("RV-9", "2027-02-02", "", "Lina", {}),
            ("RV-9", "2027-02-02", "done", "Lina", {}),
            ("RV-9", "2027-02-02", "pending", "", {}),
            ("RV-9", "2027-02-02", "reviewed", "Lina", {}),
            (
                "RV-9",
                "2027-02-02",
                "reviewed",
                "Lina",
                {"reviewed_date": "2027-02-01"},
            ),
            (
                "RV-9",
                "2027-02-02",
                "pending",
                "Lina",
                {"reviewed_date": "2027-02-04"},
            ),
        ]
        for reference, ready, state, reviewer, kw in bad_entries:
            with self.assertRaises(StoreError, msg=(reference, state)):
                store.add_review_sla_entry(
                    batch_id, reference, ready, state, reviewer, "QA lead", **kw
                )
        with self.assertRaises(StoreError):
            store.add_review_sla_entry(
                999999, "RV-9", "2027-02-02", "pending", "Lina", "QA lead"
            )
        # Withdrawing the target leaves the share undefined, not 0.
        store.withdraw_review_sla_target(
            batch_id, target, "contract renegotiated", "QA lead"
        )
        report = store.review_sla(batch_id)
        self.assertIsNone(report["target_days"])
        self.assertIsNone(report["percent_within"])
        self.assertEqual(report["reviewed"], 1)
        store.restore_review_sla_target(batch_id, target, "it stands", "QA lead")
        report = store.review_sla(batch_id)
        self.assertEqual(str(report["percent_within"]), "100.00")


if __name__ == "__main__":
    unittest.main()
