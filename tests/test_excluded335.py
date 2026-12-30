"""Accept-single must mirror the adjudication guards.

Accepting a single-labeled task decides its final, so an excluded task
must not be accepted while excluded (the final would silently appear
when the exclusion is undone), bulk accept must skip excluded tasks
instead of deciding them, and a huge acceptance reason is refused
named, like the adjudication reason cap.
"""

import pathlib
import unittest

from labelward.importers import parse_label_studio
from labelward.store import Store, StoreError

FIXTURES = pathlib.Path(__file__).resolve().parent.parent / "fixtures"
LABELS = ["positive", "negative", "neutral"]
NAMES = {"11": "Sara", "12": "Omar"}


class Excluded335Test(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)
        content = (FIXTURES / "clean/label-studio-export.json").read_text(
            encoding="utf-8"
        )
        result = parse_label_studio(
            content, LABELS, annotator_map=NAMES, date_field="received_date"
        )
        self.batch_id, _ = self.store.create_batch_from_import(
            "excluded335", "classification", LABELS, "label_studio", result
        )
        self.items = {i["external_id"]: i for i in self.store.list_items(self.batch_id)}
        # Fixture task 11 has exactly one finished label, no open work.
        state = self.store.item_state(self.items["11"]["id"])
        self.assertEqual(len(state["active_submissions"]), 1)
        self.assertEqual(state["open_assignments"], [])
        self.assertIsNone(state["final"])

    def test_accept_single_excluded_refused_nothing_saved(self) -> None:
        item = self.items["11"]
        self.store.exclude_item(item["id"], "duplicate335", "Lead335")
        with self.assertRaises(StoreError) as ctx:
            self.store.accept_single(item["id"], "Lead335", "why335")
        message = str(ctx.exception)
        self.assertIn("excluded", message.lower())
        self.assertIn("duplicate335", message)
        self.assertIn("Lead335", message)
        state = self.store.item_state(item["id"])
        self.assertIsNone(state["accepted_single"])
        self.assertIsNone(state["final"])
        # Undoing the exclusion must not silently activate a final
        # decided while the task was excluded.
        self.assertTrue(self.store.unexclude_item(item["id"], "Lead335"))
        state = self.store.item_state(item["id"])
        self.assertIsNone(state["accepted_single"])
        self.assertIsNone(state["final"])
        # In the open, the same acceptance is saved.
        self.store.accept_single(item["id"], "Lead335", "why335")
        state = self.store.item_state(item["id"])
        self.assertIsNotNone(state["accepted_single"])
        self.assertIsNotNone(state["final"])

    def test_accept_all_singles_skips_excluded(self) -> None:
        item = self.items["11"]
        self.store.exclude_item(item["id"], "held335", "Lead335")
        accepted = self.store.accept_all_singles(self.batch_id, "Lead335", "bulk335")
        self.assertNotIn("11", accepted)
        state = self.store.item_state(item["id"])
        self.assertIsNone(state["accepted_single"])
        self.assertIsNone(state["final"])

    def test_huge_accept_reason_refused_named_nothing_saved(self) -> None:
        item = self.items["11"]
        with self.assertRaises(StoreError) as ctx:
            self.store.accept_single(item["id"], "Lead335", "x" * 500000)
        message = str(ctx.exception)
        self.assertIn("500000", message)
        self.assertIn("50000", message)
        self.assertIsNone(self.store.item_state(item["id"])["accepted_single"])


if __name__ == "__main__":
    unittest.main()
