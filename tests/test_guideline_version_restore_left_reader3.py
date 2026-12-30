"""Restoring a guideline version cannot resurrect a pending ack
for a labeler who left.

Hand expectation: Sara's pending acknowledgement of v2 was recorded
while she was on the team, the version was withdrawn, then Sara
left 2026-12-15 (moved away). Restoring v2 is refused naming Sara,
the left date and reason, and v2 stays withdrawn -- otherwise the
acknowledgement gate waits again on someone who no longer works
there. Version v1, which Sara acknowledged 2026-12-03 before
leaving and Omar still has pending, is history: withdrawing and
restoring it records, standing versions exactly 1 (v1), standing
acknowledgements exactly 2.
"""

import unittest

from labelward.import_csv import parse_csv
from labelward.store import Store
from labelward.store_common import StoreError

LABELS = ["positive", "negative"]


class GuidelineVersionRestoreLeftTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        result = parse_csv("id,text\nt-1,one\nt-2,two\n", LABELS)
        assert not result["errors"], result["errors"]
        batch_id, _ = self.store.create_batch_from_import(
            "version-restore-left-batch", "classification", LABELS, "csv", result
        )
        assert batch_id is not None
        self.batch_id = int(batch_id)
        sara, _ = self.store.add_labeler("Sara", joined_date="2026-11-01")
        omar, _ = self.store.add_labeler("Omar")
        self.sara_id = int(sara["id"])
        self.store.assign_batch(self.batch_id, [sara["id"], omar["id"]], 0)
        self.v1 = self.store.add_guideline_version(
            self.batch_id, "v1", "2026-12-01", "first rules", "QA lead"
        )
        self.store.add_guideline_ack(
            self.batch_id,
            self.v1,
            "Sara",
            "acknowledged",
            "QA lead",
            ack_date="2026-12-03",
        )
        self.store.add_guideline_ack(
            self.batch_id, self.v1, "Omar", "pending", "QA lead"
        )
        self.v2 = self.store.add_guideline_version(
            self.batch_id, "v2", "2026-12-01", "clearer examples", "QA lead"
        )
        self.store.add_guideline_ack(
            self.batch_id, self.v2, "Sara", "pending", "QA lead"
        )
        self.store.withdraw_guideline_version(
            self.batch_id, self.v2, "sent by mistake", "QA lead"
        )
        self.store.mark_labeler_left(
            self.sara_id, "moved away", "QA lead", left_date="2026-12-15"
        )

    def tearDown(self) -> None:
        self.store.close()

    def test_restore_version_pending_left_ack_refused(self) -> None:
        with self.assertRaises(StoreError) as caught:
            self.store.restore_guideline_version(
                self.batch_id, self.v2, "bring it back", "QA lead"
            )
        message = str(caught.exception)
        self.assertIn("Sara", message)
        self.assertIn("2026-12-15", message)
        self.assertIn("moved away", message)

        self.store.withdraw_guideline_version(
            self.batch_id, self.v1, "pause", "QA lead"
        )
        self.store.restore_guideline_version(
            self.batch_id, self.v1, "resume", "QA lead"
        )
        report = self.store.guideline_version(self.batch_id)
        standing = [v for v in report["versions"] if not v["withdrawn"]]
        self.assertEqual([v["version"] for v in standing], ["v1"])
        acks = [ack for v in standing for ack in v["acks"] if not ack["withdrawn"]]
        self.assertEqual(
            sorted((a["labeler_name"], a["state"]) for a in acks),
            [("Omar", "pending"), ("Sara", "acknowledged")],
        )


if __name__ == "__main__":
    unittest.main()
