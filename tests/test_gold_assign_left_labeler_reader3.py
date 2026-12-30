"""Gold tasks cannot be assigned to a labeler who left.

Hand expectation: Sara left 2026-12-15 (moved away). Assigning
the batch's two gold tasks G1/G2 to Sara is refused naming her,
the left date and reason, and no assignment is created -- the
same refusal new batch assignments already give. Assigning the
same two gold tasks to Omar (still on the team) creates exactly
2 assignments, both his.
"""

import unittest

from labelward.importers import parse_csv
from labelward.store import Store
from labelward.store_common import StoreError

LABELS = ["positive", "negative"]


class GoldAssignLeftLabelerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        result = parse_csv("id,text\nt-1,one\n", LABELS)
        assert not result["errors"], result["errors"]
        batch_id, _ = self.store.create_batch_from_import(
            "week-batch", "classification", LABELS, "csv", result
        )
        assert batch_id is not None
        self.batch_id = int(batch_id)
        self.store.add_gold_task(self.batch_id, "G1", "gold one", "positive", "QA lead")
        self.store.add_gold_task(self.batch_id, "G2", "gold two", "negative", "QA lead")
        sara, _ = self.store.add_labeler("Sara", joined_date="2026-11-01")
        self.sara_id = int(sara["id"])
        omar, _ = self.store.add_labeler("Omar")
        self.omar_id = int(omar["id"])
        self.store.mark_labeler_left(
            self.sara_id, "moved away", "QA lead", left_date="2026-12-15"
        )

    def tearDown(self) -> None:
        self.store.close()

    def test_gold_assign_to_left_labeler_refused(self) -> None:
        with self.assertRaises(StoreError) as caught:
            self.store.assign_gold(self.batch_id, [self.sara_id], "QA lead")
        message = str(caught.exception)
        self.assertIn("Sara", message)
        self.assertIn("2026-12-15", message)
        self.assertIn("moved away", message)
        self.assertEqual(self.store.assignments_for_labeler(self.sara_id), [])

        created = self.store.assign_gold(self.batch_id, [self.omar_id], "QA lead")
        self.assertEqual(created, 2)
        queue = self.store.assignments_for_labeler(self.omar_id)
        self.assertEqual(sorted(a["external_id"] for a in queue), ["G1", "G2"])


if __name__ == "__main__":
    unittest.main()
