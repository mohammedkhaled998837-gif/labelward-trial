"""A handover cannot give new work to a labeler who left.

Hand expectation: Sara left 2026-12-15 (moved away). A handover
handing the shift TO Sara is refused naming her, the left date
and reason, and nothing is saved -- the same refusal new
assignments, quiz attempts, queue work and training sessions
already give. Sara handing over TO Omar (still on the team) is
recorded, because that is her outgoing paperwork, not new work
for her; an open item on it owned by Sara is refused the same
way, while the same item owned by Omar records exactly one open
item.
"""

import unittest

from labelward.store import Store
from labelward.store_common import StoreError


class HandoverLeftLabelerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        sara, _ = self.store.add_labeler("Sara", joined_date="2026-11-01")
        self.store.add_labeler("Omar")
        self.store.mark_labeler_left(
            sara["id"], "moved away", "QA lead", left_date="2026-12-15"
        )

    def tearDown(self) -> None:
        self.store.close()

    def test_handover_to_left_labeler_refused(self) -> None:
        with self.assertRaises(StoreError) as caught:
            self.store.create_handover(
                "2026-12-30 evening",
                from_name="Omar",
                to_name="Sara",
                note="finish the open batch",
                created_by="QA lead",
            )
        message = str(caught.exception)
        self.assertIn("Sara", message)
        self.assertIn("2026-12-15", message)
        self.assertIn("moved away", message)
        self.assertEqual(self.store.list_handovers(), [])

        handover_id = self.store.create_handover(
            "2026-12-30 evening",
            from_name="Sara",
            to_name="Omar",
            note="finish the open batch",
            created_by="QA lead",
        )
        with self.assertRaises(StoreError) as caught_item:
            self.store.add_handover_item(
                handover_id,
                "recheck item t-1",
                owner="Sara",
                created_by="QA lead",
            )
        self.assertIn("Sara", str(caught_item.exception))
        self.store.add_handover_item(
            handover_id,
            "recheck item t-1",
            owner="Omar",
            created_by="QA lead",
        )
        handover = self.store.get_handover(handover_id)
        assert handover is not None
        self.assertEqual(handover["open_count"], 1)
        self.assertEqual(handover["items"][0]["owner"], "Omar")


if __name__ == "__main__":
    unittest.main()
