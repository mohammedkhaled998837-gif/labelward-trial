"""A pending guideline acknowledgement cannot wait on a labeler who left.

Hand expectation: Sara left 2026-12-15 (moved away). Recording a
pending acknowledgement of v2 (effective 2026-12-01) for Sara is
refused naming her, the left date and reason, and nothing is
saved -- the acknowledgement gate would wait on someone who no
longer works there, and new work for her is refused everywhere
else. An acknowledgement dated after she left (2026-12-16) is
refused naming both dates. One she actually gave before leaving
(2026-12-03) is history and still records; Omar, still on the
team, can be pending. Standing acknowledgements: exactly 2
(Sara acknowledged, Omar pending).
"""

import unittest

from labelward.import_csv import parse_csv
from labelward.store import Store
from labelward.store_common import StoreError

LABELS = ["positive", "negative"]


class GuidelineAckLeftLabelerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        result = parse_csv("id,text\nt-1,one\nt-2,two\n", LABELS)
        assert not result["errors"], result["errors"]
        batch_id, _ = self.store.create_batch_from_import(
            "ack-left-batch", "classification", LABELS, "csv", result
        )
        assert batch_id is not None
        self.batch_id = int(batch_id)
        sara, _ = self.store.add_labeler("Sara", joined_date="2026-11-01")
        omar, _ = self.store.add_labeler("Omar")
        self.store.assign_batch(self.batch_id, [sara["id"], omar["id"]], 0)
        self.store.mark_labeler_left(
            int(sara["id"]), "moved away", "QA lead", left_date="2026-12-15"
        )
        self.version_id = self.store.add_guideline_version(
            self.batch_id, "v2", "2026-12-01", "clearer examples", "QA lead"
        )

    def tearDown(self) -> None:
        self.store.close()

    def test_pending_ack_for_left_labeler_refused(self) -> None:
        with self.assertRaises(StoreError) as caught:
            self.store.add_guideline_ack(
                self.batch_id, self.version_id, "Sara", "pending", "QA lead"
            )
        message = str(caught.exception)
        self.assertIn("Sara", message)
        self.assertIn("2026-12-15", message)
        self.assertIn("moved away", message)

        with self.assertRaises(StoreError) as caught:
            self.store.add_guideline_ack(
                self.batch_id,
                self.version_id,
                "Sara",
                "acknowledged",
                "QA lead",
                ack_date="2026-12-16",
            )
        message = str(caught.exception)
        self.assertIn("2026-12-16", message)
        self.assertIn("2026-12-15", message)

        self.store.add_guideline_ack(
            self.batch_id,
            self.version_id,
            "Sara",
            "acknowledged",
            "QA lead",
            ack_date="2026-12-03",
            note="read it",
        )
        self.store.add_guideline_ack(
            self.batch_id, self.version_id, "Omar", "pending", "QA lead"
        )
        report = self.store.guideline_version(self.batch_id)
        acks = [
            ack
            for version in report["versions"]
            for ack in version["acks"]
            if not ack["withdrawn"]
        ]
        self.assertEqual(
            sorted((ack["labeler_name"], ack["state"]) for ack in acks),
            [("Omar", "pending"), ("Sara", "acknowledged")],
        )


if __name__ == "__main__":
    unittest.main()
