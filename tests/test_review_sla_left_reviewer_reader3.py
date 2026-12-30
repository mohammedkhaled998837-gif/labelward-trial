"""A pending review packet cannot wait on a reviewer who left.

Hand expectation: Sara left 2026-12-15 (moved away). A pending
packet naming Sara as reviewer is refused naming her, the left
date and reason, and nothing is saved -- the packet would wait on
someone who no longer works there. A packet she reviewed after
leaving (ready 2026-12-10, reviewed 2026-12-16) is refused naming
both dates. One she actually reviewed before leaving (ready
2026-12-10, reviewed 2026-12-12, turnaround 2 days by hand) is
history and still records; Omar, still on the team, can hold a
pending packet. Standing packets: exactly 2. Restoring a withdrawn
pending packet whose reviewer has since left (Mona) is refused the
same way.
"""

import unittest

from labelward.import_csv import parse_csv
from labelward.store import Store
from labelward.store_common import StoreError

LABELS = ["positive", "negative"]


class ReviewSlaLeftReviewerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        result = parse_csv("id,text\nt-1,one\nt-2,two\n", LABELS)
        assert not result["errors"], result["errors"]
        batch_id, _ = self.store.create_batch_from_import(
            "sla-left-batch", "classification", LABELS, "csv", result
        )
        assert batch_id is not None
        self.batch_id = int(batch_id)
        sara, _ = self.store.add_labeler("Sara", joined_date="2026-11-01")
        self.store.add_labeler("Omar")
        mona, _ = self.store.add_labeler("Mona", joined_date="2026-11-01")
        self.mona_id = int(mona["id"])
        self.store.mark_labeler_left(
            int(sara["id"]), "moved away", "QA lead", left_date="2026-12-15"
        )

    def tearDown(self) -> None:
        self.store.close()

    def test_pending_packet_for_left_reviewer_refused(self) -> None:
        with self.assertRaises(StoreError) as caught:
            self.store.add_review_sla_entry(
                self.batch_id, "PKT-1", "2026-12-10", "pending", "Sara", "QA lead"
            )
        message = str(caught.exception)
        self.assertIn("Sara", message)
        self.assertIn("2026-12-15", message)
        self.assertIn("moved away", message)

        with self.assertRaises(StoreError) as caught:
            self.store.add_review_sla_entry(
                self.batch_id,
                "PKT-2",
                "2026-12-10",
                "reviewed",
                "Sara",
                "QA lead",
                reviewed_date="2026-12-16",
            )
        message = str(caught.exception)
        self.assertIn("2026-12-16", message)
        self.assertIn("2026-12-15", message)

        self.store.add_review_sla_entry(
            self.batch_id,
            "PKT-3",
            "2026-12-10",
            "reviewed",
            "Sara",
            "QA lead",
            reviewed_date="2026-12-12",
        )
        self.store.add_review_sla_entry(
            self.batch_id, "PKT-4", "2026-12-10", "pending", "Omar", "QA lead"
        )
        report = self.store.review_sla(self.batch_id)
        self.assertEqual(report["standing_entries"], 2)
        by_reference = {e["reference"]: e for e in report["entries"]}
        self.assertEqual(by_reference["PKT-3"]["turnaround_days"], 2)
        self.assertEqual(by_reference["PKT-4"]["state"], "pending")

        mona_packet = self.store.add_review_sla_entry(
            self.batch_id, "PKT-5", "2026-12-10", "pending", "Mona", "QA lead"
        )
        self.store.withdraw_review_sla_entry(
            self.batch_id, mona_packet, "duplicate packet", "QA lead"
        )
        self.store.mark_labeler_left(
            self.mona_id, "contract ended", "QA lead", left_date="2026-12-20"
        )
        with self.assertRaises(StoreError) as caught:
            self.store.restore_review_sla_entry(
                self.batch_id, mona_packet, "needed again", "QA lead"
            )
        self.assertIn("Mona", str(caught.exception))
        report = self.store.review_sla(self.batch_id)
        self.assertEqual(report["standing_entries"], 2)


if __name__ == "__main__":
    unittest.main()
