"""A withdrawn handover item cannot be reopened from a stale page.

Hand expectation: an item closed by Omar, then withdrawn as a
duplicate, keeps done_by Omar while withdrawn. A reopen submitted
from a page opened before the withdrawal is refused by name and
changes nothing, so restoring the item brings it back done by
Omar (open 0, done 1), not silently open with the closer erased.
"""

import unittest

from labelward.store_common import StoreError
from tests.http_helper import HttpDay


class HandoverReopenWithdrawnTest(unittest.TestCase):
    def test_reopen_refused_while_item_withdrawn(self) -> None:
        store = HttpDay().store
        hid = store.create_handover(
            "2027-01-04 night",
            from_name="Sara",
            to_name="Omar",
            note="Batch 12 disagreements waiting",
            created_by="QA lead",
        )
        item = store.add_handover_item(
            hid, "Adjudicate batch 12 leftovers", owner="Omar", created_by="Sara"
        )
        store.close_handover_item(hid, item, actor="Omar")
        store.withdraw_handover_item(hid, item, "duplicate entry", "QA lead")

        with self.assertRaises(StoreError) as caught:
            store.reopen_handover_item(hid, item, reason="still blocked", actor="Omar")
        self.assertIn("withdrawn", str(caught.exception))

        store.restore_handover_item(hid, item, "not a duplicate", "QA lead")
        row = store.get_handover(hid)
        assert row is not None
        self.assertEqual((row["open_count"], row["done_count"]), (0, 1))
        self.assertEqual(row["items"][0]["done_by"], "Omar")
        self.assertIsNotNone(row["items"][0]["done_at"])


if __name__ == "__main__":
    unittest.main()
