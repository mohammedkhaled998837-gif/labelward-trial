"""Reader 3: restoring a missing checklist item cannot resurrect
pending work for a labeler who has since left.

Hand expectation: a missing item owned by Sara is withdrawn while
she is still on the team; Sara then leaves on 2026-12-15 (moved
away). Restoring it is refused naming her and the left date, and
the checklist still stands at exactly Omar's one done item
(standing 1, done 1, missing 0) -- the same refusal adding a new
missing item for her already gives. Omar's missing item,
withdrawn and restored, records again: standing 2, done 1,
missing 1.
"""

import unittest

from labelward.importers import parse_csv
from labelward.store import Store
from labelward.store_common import StoreError

LABELS = ["positive", "negative"]


class ChecklistRestoreLeftReader3Test(unittest.TestCase):
    def test_restore_missing_item_for_left_owner_refused(self) -> None:
        store = Store(":memory:")
        try:
            result = parse_csv("id,text\nt-1,one\n", LABELS)
            self.assertFalse(result["errors"])
            batch_id, _ = store.create_batch_from_import(
                "checklist-batch", "classification", LABELS, "csv", result
            )
            assert batch_id is not None
            batch_id = int(batch_id)
            sara, _ = store.add_labeler("Sara", joined_date="2026-11-01")
            store.add_labeler("Omar", joined_date="2026-11-01")

            sara_missing = store.add_delivery_checklist_item(
                batch_id,
                "Quality report attached",
                "Sara",
                "2026-12-20",
                "missing",
                "QA lead",
            )
            omar_missing = store.add_delivery_checklist_item(
                batch_id,
                "Final labels exported",
                "Omar",
                "2026-12-20",
                "missing",
                "QA lead",
            )
            store.add_delivery_checklist_item(
                batch_id,
                "Guideline version noted",
                "Omar",
                "2026-12-14",
                "done",
                "QA lead",
                done_date="2026-12-14",
                done_by="Omar",
            )
            store.withdraw_delivery_checklist_item(
                batch_id, sara_missing, "held for now", "QA lead"
            )
            store.withdraw_delivery_checklist_item(
                batch_id, omar_missing, "held for now", "QA lead"
            )
            store.mark_labeler_left(
                int(sara["id"]), "moved away", "QA lead", left_date="2026-12-15"
            )

            with self.assertRaises(StoreError) as caught:
                store.restore_delivery_checklist_item(
                    batch_id, sara_missing, "needed again", "QA lead"
                )
            message = str(caught.exception)
            self.assertIn("Sara", message)
            self.assertIn("2026-12-15", message)
            self.assertIn("moved away", message)
            report = store.delivery_checklist(batch_id)
            self.assertEqual(
                (report["standing"], report["done"], report["missing"]),
                (1, 1, 0),
            )

            store.restore_delivery_checklist_item(
                batch_id, omar_missing, "needed again", "QA lead"
            )
            report = store.delivery_checklist(batch_id)
            self.assertEqual(
                (report["standing"], report["done"], report["missing"]),
                (2, 1, 1),
            )
        finally:
            store.close()


if __name__ == "__main__":
    unittest.main()
