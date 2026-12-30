"""Delivered-final, excluded-task, and identity guards.

1. A delivered batch's final cannot change quietly through labeler
   actions: resubmit, withdraw, exclude, and renaming an in-use label
   are refused named, pointing at Correct delivered final.
2. Excluded tasks get no work: submitting a pending assignment on an
   excluded task is refused, and assignment creates none for them.
3. Instruction-set and cause-category identity is canonical (NFC,
   zero-width removed, case-insensitive) with the 300-char name cap,
   and an instruction label set cannot hold case variants of a label.
4. A pattern cause can only be recorded for an error pattern that
   exists, and clearing one needs a named actor.
"""

from __future__ import annotations

import unittest
from typing import TYPE_CHECKING

from labelward import exporters
from labelward.importers import parse_csv
from labelward.store import Store, StoreError

if TYPE_CHECKING:
    from labelward.store_batches_assign import LabelerQueueRow
    from labelward.store_common import Annotation

LABELS = ["up", "down"]


def ann(label: str) -> list[Annotation]:
    return [{"label": label, "bbox": None, "coord": None}]


def make_batch(store: Store, name: str, count: int) -> int:
    lines = ["id,text"] + [f"3710{i},task {i}" for i in range(1, count + 1)]
    result = parse_csv("\n".join(lines) + "\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    if not isinstance(batch_id, int):
        raise AssertionError(f"import of {name!r} created no batch")
    return batch_id


def assignment_map(
    store: Store, batch_id: int
) -> dict[tuple[str, str], LabelerQueueRow]:
    by_key: dict[tuple[str, str], LabelerQueueRow] = {}
    for labeler in store.list_labelers():
        for a in store.assignments_for_labeler(labeler["id"]):
            if a["batch_id"] == batch_id:
                by_key[(a["external_id"], labeler["name"])] = a
    return by_key


class Delivered371Test(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)
        self.mona, _ = self.store.add_labeler("Mona371")
        self.omar, _ = self.store.add_labeler("Omar371")
        self.batch = make_batch(self.store, "flip371", 2)
        self.store.assign_batch(self.batch, [self.mona["id"], self.omar["id"]], 2)
        self.by_key = assignment_map(self.store, self.batch)
        for key in self.by_key:
            self.store.submit(self.by_key[key]["id"], ann("up"))
        self.items = {i["external_id"]: i for i in self.store.list_items(self.batch)}
        exporters.make_delivery(self.store, self.batch, "csv", created_by="Lead371")

    def final_label(self, external_id: str) -> str | None:
        state = self.store.item_state(self.items[external_id]["id"])
        return state["final"]["label"] if state["final"] else None

    def test_resubmit_after_delivery_refused_final_kept(self) -> None:
        with self.assertRaises(StoreError) as ctx:
            self.store.submit(self.by_key[("37101", "Mona371")]["id"], ann("down"))
        self.assertIn("delivered", str(ctx.exception))
        self.assertIn("Correct delivered final", str(ctx.exception))
        self.assertEqual(self.final_label("37101"), "up")

    def test_withdraw_after_delivery_refused_final_kept(self) -> None:
        with self.assertRaises(StoreError) as ctx:
            self.store.withdraw_label(
                self.by_key[("37101", "Omar371")]["id"], "Lead371"
            )
        self.assertIn("delivered", str(ctx.exception))
        self.assertEqual(self.final_label("37101"), "up")

    def test_exclude_delivered_task_refused(self) -> None:
        with self.assertRaises(StoreError) as ctx:
            self.store.exclude_item(
                self.items["37101"]["id"], "late exclusion", "Lead371"
            )
        self.assertIn("delivered", str(ctx.exception))
        state = self.store.item_state(self.items["37101"]["id"])
        self.assertIsNone(state["exclusion"])
        self.assertEqual(self.final_label("37101"), "up")

    def test_rename_in_use_label_after_delivery_refused(self) -> None:
        with self.assertRaises(StoreError) as ctx:
            self.store.rename_label(self.batch, "up", "north371", "Lead371")
        self.assertIn("delivered", str(ctx.exception))
        self.assertEqual(self.store.get_batch(self.batch)["label_set"], LABELS)
        self.assertEqual(self.final_label("37101"), "up")


class ExcludedWork371Test(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)
        self.mona, _ = self.store.add_labeler("Mona371")

    def test_submit_on_excluded_refused_then_unexclude_works(self) -> None:
        batch = make_batch(self.store, "excluded371", 2)
        self.store.assign_batch(batch, [self.mona["id"]], 0)
        items = {i["external_id"]: i for i in self.store.list_items(batch)}
        self.store.exclude_item(items["37101"]["id"], "duplicate source", "Lead371")
        by_key = assignment_map(self.store, batch)
        with self.assertRaises(StoreError) as ctx:
            self.store.submit(by_key[("37101", "Mona371")]["id"], ann("up"))
        self.assertIn("excluded", str(ctx.exception))
        self.assertIn("duplicate source", str(ctx.exception))
        state = self.store.item_state(items["37101"]["id"])
        self.assertEqual(state["all_submissions"], [])
        self.store.unexclude_item(items["37101"]["id"], "Lead371")
        self.store.submit(by_key[("37101", "Mona371")]["id"], ann("up"))
        state = self.store.item_state(items["37101"]["id"])
        self.assertEqual(len(state["all_submissions"]), 1)

    def test_assign_creates_none_for_excluded(self) -> None:
        batch = make_batch(self.store, "assign371", 2)
        items = {i["external_id"]: i for i in self.store.list_items(batch)}
        self.store.exclude_item(items["37102"]["id"], "out of scope", "Lead371")
        outcome = self.store.assign_batch(batch, [self.mona["id"]], 0)
        self.assertEqual(outcome["created"], 1)
        self.assertEqual(outcome["excluded_items"], ["37102"])
        by_key = assignment_map(self.store, batch)
        self.assertNotIn(("37102", "Mona371"), by_key)
        self.store.unexclude_item(items["37102"]["id"], "Lead371")
        outcome = self.store.assign_batch(batch, [self.mona["id"]], 0)
        self.assertEqual(outcome["created"], 1)
        self.assertIn(("37102", "Mona371"), assignment_map(self.store, batch))


class Identity371Test(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)

    def test_instruction_set_identity_and_cap(self) -> None:
        self.store.create_instruction_set(
            "Guide371", ["yes", "no"], "Read carefully.", "Lead371"
        )
        for variant in ("Guide\u200b371", "guide371", " Guide371 "):
            with self.assertRaises(StoreError) as ctx:
                self.store.create_instruction_set(
                    variant, ["yes", "no"], "Other text.", "Lead371"
                )
            self.assertIn("Guide371", str(ctx.exception))
        iset = self.store.create_instruction_set(
            "Cafe\u0301371", ["yes", "no"], "Text.", "Lead371"
        )  # NFD
        self.assertEqual(iset["name"], "Caf\u00e9371")  # NFC stored
        with self.assertRaises(StoreError):
            self.store.create_instruction_set(
                "Caf\u00e9371", ["yes", "no"], "Text.", "Lead371"
            )
        with self.assertRaises(StoreError) as ctx:
            self.store.create_instruction_set(
                "g" * 5007, ["yes", "no"], "Text.", "Lead371"
            )
        self.assertIn("5007", str(ctx.exception))
        self.assertIn("300", str(ctx.exception))
        self.assertEqual(len(self.store.list_instruction_sets()), 2)
        ok = self.store.create_instruction_set(
            "h" * 300, ["yes", "no"], "Text.", "Lead371"
        )
        self.assertEqual(len(ok["name"]), 300)

    def test_instruction_label_set_case_variants_refused(self) -> None:
        with self.assertRaises(StoreError) as ctx:
            self.store.create_instruction_set(
                "Case371", ["Yes371", "YES371"], "Text.", "Lead371"
            )
        self.assertIn("Yes371", str(ctx.exception))
        self.assertEqual(self.store.list_instruction_sets(), [])

    def test_cause_category_identity_cap_and_rename(self) -> None:
        cause = self.store.add_cause_category("Cause371", "Lead371")
        other = self.store.add_cause_category("Other371", "Lead371")
        for variant in ("Cause\u200b371", "cause371", " Cause371 "):
            with self.assertRaises(StoreError) as ctx:
                self.store.add_cause_category(variant, "Lead371")
            self.assertIn("Cause371", str(ctx.exception))
        with self.assertRaises(StoreError) as ctx:
            self.store.rename_cause_category(other["id"], "Cause\u200b371", "Lead371")
        self.assertIn("Cause371", str(ctx.exception))
        with self.assertRaises(StoreError) as ctx:
            self.store.add_cause_category("c" * 5012, "Lead371")
        self.assertIn("5012", str(ctx.exception))
        self.assertIn("300", str(ctx.exception))
        self.assertEqual(len(self.store.list_cause_categories()), 2)
        renamed = self.store.rename_cause_category(
            cause["id"], "Cause371 renamed", "Lead371"
        )
        self.assertEqual(renamed["name"], "Cause371 renamed")


class PatternCause371Test(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)
        self.mona, _ = self.store.add_labeler("Mona371")
        self.omar, _ = self.store.add_labeler("Omar371")
        batch = make_batch(self.store, "cause371", 1)
        self.store.assign_batch(batch, [self.mona["id"], self.omar["id"]], 1)
        by_key = assignment_map(self.store, batch)
        self.store.submit(by_key[("37101", "Mona371")]["id"], ann("up"))
        self.store.submit(by_key[("37101", "Omar371")]["id"], ann("down"))
        item = self.store.list_items(batch)[0]
        self.store.adjudicate(item["id"], ann("down"), "The text says down.", "Lead371")
        self.category = self.store.add_cause_category("boundary missed", "Lead371")

    def test_ghost_patterns_refused_real_one_recorded(self) -> None:
        for chose, final in (("up", "up"), ("ghost371", "never371")):
            with self.assertRaises(StoreError) as ctx:
                self.store.set_pattern_cause(
                    self.mona["id"], chose, final, None, self.category["id"], "Lead371"
                )
            self.assertIn("no error pattern", str(ctx.exception))
        # The ghost attempts must not block removing the category.
        self.store.set_pattern_cause(
            self.mona["id"], "up", "down", None, self.category["id"], "Lead371"
        )
        patterns = self.store.error_patterns()["patterns"]
        self.assertEqual(len(patterns), 1)
        self.assertEqual(patterns[0]["cause"], "boundary missed")

    def test_clear_needs_named_actor(self) -> None:
        self.store.set_pattern_cause(
            self.mona["id"], "up", "down", None, self.category["id"], "Lead371"
        )
        with self.assertRaises(StoreError) as ctx:
            self.store.clear_pattern_cause(self.mona["id"], "up", "down", None, "")
        self.assertIn("who cleared", str(ctx.exception))
        patterns = self.store.error_patterns()["patterns"]
        self.assertEqual(patterns[0]["cause"], "boundary missed")
        self.store.clear_pattern_cause(self.mona["id"], "up", "down", None, "Lead371")
        patterns = self.store.error_patterns()["patterns"]
        self.assertIsNone(patterns[0]["cause"])
        self.store.remove_cause_category(self.category["id"], "Lead371")


if __name__ == "__main__":
    unittest.main()
