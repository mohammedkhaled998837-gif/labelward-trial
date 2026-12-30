"""A missing checklist item cannot be owned by a labeler who left.

Hand expectation: Sara left 2026-12-15 (moved away). Declaring a
missing delivery-checklist item owned by Sara is refused naming
her, the left date and reason, and nothing is saved -- new work
for her is refused everywhere else. The same item owned by Omar
(still on the team) is the one standing missing item. A done
item Sara finished before leaving can still be declared with her
as owner: that is history, not new work.
"""

import unittest

from labelward.importers import parse_csv
from labelward.store import Store
from labelward.store_common import StoreError

LABELS = ["positive", "negative"]


class ChecklistMissingOwnerLeftTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        result = parse_csv("id,text\nt-1,one\n", LABELS)
        assert not result["errors"], result["errors"]
        batch_id, _ = self.store.create_batch_from_import(
            "week-batch", "classification", LABELS, "csv", result
        )
        assert batch_id is not None
        self.batch_id = int(batch_id)
        sara, _ = self.store.add_labeler("Sara", joined_date="2026-11-01")
        self.store.add_labeler("Omar")
        self.store.mark_labeler_left(
            int(sara["id"]), "moved away", "QA lead", left_date="2026-12-15"
        )

    def tearDown(self) -> None:
        self.store.close()

    def test_missing_item_owned_by_left_labeler_refused(self) -> None:
        with self.assertRaises(StoreError) as caught:
            self.store.add_delivery_checklist_item(
                self.batch_id,
                "Quality report attached",
                "Sara",
                "2026-12-20",
                "missing",
                "QA lead",
            )
        message = str(caught.exception)
        self.assertIn("Sara", message)
        self.assertIn("2026-12-15", message)
        self.assertIn("moved away", message)
        self.assertEqual(self.store.delivery_checklist(self.batch_id)["standing"], 0)

        self.store.add_delivery_checklist_item(
            self.batch_id,
            "Quality report attached",
            "Omar",
            "2026-12-20",
            "missing",
            "QA lead",
        )
        self.store.add_delivery_checklist_item(
            self.batch_id,
            "Final labels exported",
            "Sara",
            "2026-12-14",
            "done",
            "QA lead",
            done_date="2026-12-14",
            done_by="Sara",
        )
        report = self.store.delivery_checklist(self.batch_id)
        self.assertEqual(
            (report["standing"], report["done"], report["missing"]), (2, 1, 1)
        )


if __name__ == "__main__":
    unittest.main()
