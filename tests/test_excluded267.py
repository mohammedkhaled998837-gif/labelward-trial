"""Excluded tasks cannot be adjudicated; huge reasons are refused."""

from __future__ import annotations

import pathlib
import unittest
from typing import TYPE_CHECKING

from labelward.importers import parse_label_studio
from labelward.store import Store, StoreError

if TYPE_CHECKING:
    from labelward.store_common import Annotation

FIXTURES = pathlib.Path(__file__).resolve().parent.parent / "fixtures"
LABELS = ["positive", "negative", "neutral"]
NAMES = {"11": "Sara", "12": "Omar"}


def ann(label: str) -> list[Annotation]:
    return [{"label": label, "bbox": None, "coord": None}]


class Excluded267Test(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)
        content = (FIXTURES / "clean/label-studio-export.json").read_text(
            encoding="utf-8"
        )
        result = parse_label_studio(
            content, LABELS, annotator_map=NAMES, date_field="received_date"
        )
        batch_id, _ = self.store.create_batch_from_import(
            "excluded267", "classification", LABELS, "label_studio", result
        )
        if not isinstance(batch_id, int):
            raise AssertionError("clean import created no batch")
        self.batch_id = batch_id
        self.items = {i["external_id"]: i for i in self.store.list_items(self.batch_id)}

    def test_adjudicating_excluded_task_refused_nothing_saved(self) -> None:
        item = self.items["5"]
        self.store.exclude_item(item["id"], "duplicate267", "Lead267")
        with self.assertRaises(StoreError) as ctx:
            self.store.adjudicate(item["id"], ann("negative"), "why267", "Lead267")
        message = str(ctx.exception)
        self.assertIn("excluded", message.lower())
        self.assertIn("duplicate267", message)
        self.assertIn("Lead267", message)
        state = self.store.item_state(item["id"])
        self.assertIsNone(state["adjudication"])
        self.assertIsNone(state["final"])
        # Undoing the exclusion must not silently activate a final
        # that was decided while the task was excluded.
        self.assertTrue(self.store.unexclude_item(item["id"], "Lead267"))
        state = self.store.item_state(item["id"])
        self.assertIsNone(state["adjudication"])
        self.assertIsNone(state["final"])
        # In the open, the same adjudication is accepted.
        self.store.adjudicate(item["id"], ann("negative"), "why267", "Lead267")
        self.assertEqual(
            self.store.item_state(item["id"])["final"]["label"], "negative"
        )

    def test_existing_adjudication_not_changed_while_excluded(self) -> None:
        item = self.items["6"]
        self.store.adjudicate(item["id"], ann("negative"), "first267", "Lead267")
        self.store.exclude_item(item["id"], "held267", "Lead267")
        with self.assertRaises(StoreError):
            self.store.adjudicate(item["id"], ann("positive"), "second267", "Lead267")
        state = self.store.item_state(item["id"])
        self.assertEqual(state["adjudication"]["final_label"], "negative")
        self.assertEqual(state["adjudication"]["reason"], "first267")

    def test_huge_reason_refused_named_nothing_saved(self) -> None:
        item = self.items["7"]
        with self.assertRaises(StoreError) as ctx:
            self.store.adjudicate(item["id"], ann("positive"), "x" * 500000, "Lead267")
        message = str(ctx.exception)
        self.assertIn("500000", message)
        self.assertIn("50000", message)
        self.assertIsNone(self.store.item_state(item["id"])["adjudication"])

    def test_reason_at_limit_accepted_over_limit_refused(self) -> None:
        item = self.items["8"]
        with self.assertRaises(StoreError) as ctx:
            self.store.adjudicate(item["id"], ann("negative"), "y" * 50001, "Lead267")
        self.assertIn("50001", str(ctx.exception))
        self.assertIsNone(self.store.item_state(item["id"])["adjudication"])
        self.store.adjudicate(item["id"], ann("negative"), "y" * 50000, "Lead267")
        self.assertEqual(
            len(self.store.item_state(item["id"])["adjudication"]["reason"]), 50000
        )


if __name__ == "__main__":
    unittest.main()
