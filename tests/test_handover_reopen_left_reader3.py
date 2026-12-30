"""Reader 3: reopening a closed handover item cannot resurrect
pending work for an owner who has since left.

Hand expectation: Sara's handover item is closed while she is
still on the team; Sara then leaves on 2026-12-15 (moved away).
Reopening that item is refused naming her and the left date, and
it stays done -- the same refusal creating or restoring open work
for her already gives, so open count stays 0 and done count 1.
Omar's closed item reopens as before: open count exactly 1 and
done count exactly 1 (Sara's item still done).
"""

import unittest

from labelward.store import Store
from labelward.store_common import StoreError


class HandoverReopenLeftReader3Test(unittest.TestCase):
    def test_reopen_item_for_left_owner_refused(self) -> None:
        store = Store(":memory:")
        try:
            sara, _ = store.add_labeler("Sara", joined_date="2026-11-01")
            store.add_labeler("Omar", joined_date="2026-11-01")
            handover_id = store.create_handover(
                "2026-12-14 evening",
                from_name="QA lead",
                to_name="Omar",
                note="finish the open batch",
                created_by="QA lead",
            )
            sara_item = store.add_handover_item(
                handover_id,
                "recheck item t-1",
                owner="Sara",
                created_by="QA lead",
            )
            store.close_handover_item(handover_id, sara_item, actor="Sara")
            store.mark_labeler_left(
                sara["id"], "moved away", "QA lead", left_date="2026-12-15"
            )
            with self.assertRaises(StoreError) as caught:
                store.reopen_handover_item(
                    handover_id, sara_item, reason="answer was wrong", actor="QA lead"
                )
            self.assertIn("Sara", str(caught.exception))
            self.assertIn("2026-12-15", str(caught.exception))
            handover = store.get_handover(handover_id)
            assert handover is not None
            self.assertEqual(handover["open_count"], 0)
            self.assertEqual(handover["done_count"], 1)

            omar_item = store.add_handover_item(
                handover_id,
                "recheck item t-2",
                owner="Omar",
                created_by="QA lead",
            )
            store.close_handover_item(handover_id, omar_item, actor="Omar")
            store.reopen_handover_item(
                handover_id, omar_item, reason="answer was wrong", actor="QA lead"
            )
            handover = store.get_handover(handover_id)
            assert handover is not None
            self.assertEqual(handover["open_count"], 1)
            self.assertEqual(handover["done_count"], 1)
        finally:
            store.close()
