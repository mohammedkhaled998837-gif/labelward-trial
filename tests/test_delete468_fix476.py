"""Delivered-batch guards.

1. A delivered batch cannot be deleted by typing its name: the frozen
   deliveries and their history stay, and the refusal names the
   delivery. Reversing an undelivered import still works.
2. After delivery the label set, labeler names, quality bar, and batch
   name cannot change quietly: add/remove label, swap/rename/merge
   labelers who worked the delivered batch, set/clear the quality bar,
   and rename the batch are all refused named, nothing saved. The same
   actions on undelivered work still work.
"""

import unittest

from labelward import exporters
from labelward.importers import parse_csv
from labelward.store import Store, StoreError
from labelward.store_common import Annotation

LABELS = ["up476", "down476"]


def ann(label: str) -> list[Annotation]:
    return [{"label": label, "bbox": None, "coord": None}]


def make_batch(store: Store, name: str, count: int = 2) -> int:
    lines = ["id,text"] + [f"4760{i},task {i}" for i in range(1, count + 1)]
    result = parse_csv("\n".join(lines) + "\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id: int | None
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    if batch_id is None:
        raise AssertionError("clean import created no batch")
    return batch_id


class Delivered476Test(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)
        self.nour, _ = self.store.add_labeler("Nour476")
        self.karim, _ = self.store.add_labeler("Karim476")
        self.batch = make_batch(self.store, "main476")
        self.store.assign_batch(self.batch, [self.nour["id"], self.karim["id"]], 2)
        for labeler in (self.nour, self.karim):
            for a in self.store.assignments_for_labeler(labeler["id"]):
                if a["batch_id"] == self.batch:
                    self.store.submit(a["id"], ann("up476"))
        exporters.make_delivery(self.store, self.batch, "csv", created_by="Lead476")

    def test_delete_delivered_batch_refused_history_kept(self) -> None:
        with self.assertRaises(StoreError) as ctx:
            self.store.delete_batch(self.batch, "main476")
        self.assertIn("delivered", str(ctx.exception))
        self.assertIn("main476", str(ctx.exception))
        self.assertIsNotNone(self.store.get_batch(self.batch))
        self.assertEqual(len(self.store.list_deliveries(self.batch)), 1)
        self.assertEqual(len(self.store.list_items(self.batch)), 2)

    def test_add_and_remove_label_after_delivery_refused(self) -> None:
        with self.assertRaises(StoreError) as ctx:
            self.store.add_label(self.batch, "side476", "Lead476")
        self.assertIn("delivered", str(ctx.exception))
        with self.assertRaises(StoreError) as ctx:
            self.store.remove_label(self.batch, "down476", "Lead476")
        self.assertIn("delivered", str(ctx.exception))
        self.assertEqual(self.store.get_batch(self.batch)["label_set"], LABELS)

    def test_swap_rename_merge_labelers_after_delivery_refused(self) -> None:
        with self.assertRaises(StoreError) as ctx:
            self.store.swap_labeler_names(self.nour["id"], self.karim["id"], "Lead476")
        self.assertIn("delivered", str(ctx.exception))
        with self.assertRaises(StoreError) as ctx:
            self.store.rename_labeler(self.nour["id"], "Nour Renamed476")
        self.assertIn("delivered", str(ctx.exception))
        with self.assertRaises(StoreError) as ctx:
            self.store.merge_labelers(self.nour["id"], self.karim["id"], "Lead476")
        self.assertIn("delivered", str(ctx.exception))
        names = {entry["id"]: entry["name"] for entry in self.store.list_labelers()}
        self.assertEqual(names[self.nour["id"]], "Nour476")
        self.assertEqual(names[self.karim["id"]], "Karim476")

    def test_quality_bar_and_batch_rename_after_delivery_refused(self) -> None:
        with self.assertRaises(StoreError) as ctx:
            self.store.set_quality_bar(self.batch, 99, "Lead476")
        self.assertIn("delivered", str(ctx.exception))
        with self.assertRaises(StoreError) as ctx:
            self.store.clear_quality_bar(self.batch, "Lead476")
        self.assertIn("delivered", str(ctx.exception))
        with self.assertRaises(StoreError) as ctx:
            self.store.rename_batch(self.batch, "renamed476", "Lead476")
        self.assertIn("delivered", str(ctx.exception))
        batch = self.store.get_batch(self.batch)
        self.assertEqual(batch["name"], "main476")
        self.assertIsNone(batch["quality_bar_percent"])


class Undelivered476Test(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)
        self.nour, _ = self.store.add_labeler("Nour476")
        self.karim, _ = self.store.add_labeler("Karim476")
        self.batch = make_batch(self.store, "draft476")

    def test_undelivered_actions_still_work(self) -> None:
        self.store.add_label(self.batch, "side476", "Lead476")
        self.store.remove_label(self.batch, "side476", "Lead476")
        self.store.set_quality_bar(self.batch, 80, "Lead476")
        self.store.clear_quality_bar(self.batch, "Lead476")
        self.store.rename_batch(self.batch, "draft476-renamed", "Lead476")
        self.store.swap_labeler_names(self.nour["id"], self.karim["id"], "Lead476")
        names = {entry["id"]: entry["name"] for entry in self.store.list_labelers()}
        self.assertEqual(names[self.nour["id"]], "Karim476")
        self.store.rename_labeler(self.nour["id"], "Karim Renamed476")
        self.store.delete_batch(self.batch, "draft476-renamed")
        self.assertIsNone(self.store.get_batch(self.batch))


if __name__ == "__main__":
    unittest.main()
