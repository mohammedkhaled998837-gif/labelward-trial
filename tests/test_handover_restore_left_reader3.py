"""Reader 3: restoring a handover cannot resurrect pending work
for a labeler who has since left.

Hand expectation: a handover to Sara with one open item owned by
Sara is withdrawn while she is still on the team; Sara then
leaves on 2026-12-15 (moved away). Restoring that handover is
refused naming her and the left date, and it stays withdrawn --
the same refusal creating it for her already gives. On Omar's
standing handover, an open item owned by Mona is withdrawn, Mona
leaves, and restoring the item is refused the same way, so the
open count stays 0. A done item owned by Omar, withdrawn and
restored, is history and records again: done count exactly 1.
"""

import unittest

from labelward.store import Store
from labelward.store_common import StoreError


class HandoverRestoreLeftReader3Test(unittest.TestCase):
    def test_restore_pending_work_for_left_labeler_refused(self) -> None:
        store = Store(":memory:")
        try:
            sara, _ = store.add_labeler("Sara", joined_date="2026-11-01")
            mona, _ = store.add_labeler("Mona", joined_date="2026-11-01")
            store.add_labeler("Omar", joined_date="2026-11-01")
            handover_id = store.create_handover(
                "2026-12-14 evening",
                from_name="Omar",
                to_name="Sara",
                note="finish the open batch",
                created_by="QA lead",
            )
            store.add_handover_item(
                handover_id,
                "recheck item t-1",
                owner="Sara",
                created_by="QA lead",
            )
            store.withdraw_handover(handover_id, "shift cancelled", "QA lead")
            store.mark_labeler_left(
                sara["id"], "moved away", "QA lead", left_date="2026-12-15"
            )
            with self.assertRaises(StoreError) as caught:
                store.restore_handover(handover_id, "shift is back", "QA lead")
            self.assertIn("Sara", str(caught.exception))
            self.assertIn("2026-12-15", str(caught.exception))
            handover = store.get_handover(handover_id)
            assert handover is not None
            self.assertIsNotNone(handover["withdrawn_at"])

            omar_handover = store.create_handover(
                "2026-12-16 evening",
                from_name="QA lead",
                to_name="Omar",
                note="finish the open batch",
                created_by="QA lead",
            )
            mona_item = store.add_handover_item(
                omar_handover,
                "recheck item t-2",
                owner="Mona",
                created_by="QA lead",
            )
            store.withdraw_handover_item(
                omar_handover, mona_item, "duplicate", "QA lead"
            )
            store.mark_labeler_left(
                mona["id"], "moved away", "QA lead", left_date="2026-12-17"
            )
            with self.assertRaises(StoreError) as caught_item:
                store.restore_handover_item(
                    omar_handover, mona_item, "needed again", "QA lead"
                )
            self.assertIn("Mona", str(caught_item.exception))
            self.assertIn("2026-12-17", str(caught_item.exception))
            handover = store.get_handover(omar_handover)
            assert handover is not None
            self.assertEqual(handover["open_count"], 0)

            done_item = store.add_handover_item(
                omar_handover,
                "recheck item t-3",
                owner="Omar",
                created_by="QA lead",
            )
            store.close_handover_item(omar_handover, done_item, actor="Omar")
            store.withdraw_handover_item(
                omar_handover, done_item, "filed twice", "QA lead"
            )
            store.restore_handover_item(
                omar_handover, done_item, "keep the record", "QA lead"
            )
            handover = store.get_handover(omar_handover)
            assert handover is not None
            self.assertEqual(handover["done_count"], 1)
            self.assertEqual(handover["open_count"], 0)
        finally:
            store.close()
