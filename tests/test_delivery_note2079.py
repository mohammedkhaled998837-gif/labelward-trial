"""The delivery note caps like every other written reason/note.

A note over 50,000 characters is refused by name at the delivery
step itself, with nothing recorded -- including on the
already-delivered path, where a newly typed note must not be
silently ignored. A note at exactly the limit is stored whole.
"""

from __future__ import annotations

import pathlib
import unittest
from typing import TYPE_CHECKING

from labelward.exporters import correct_final, make_delivery
from labelward.importers import parse_csv, parse_label_studio
from labelward.store import Store, StoreError

if TYPE_CHECKING:
    from labelward.export_delivery import DeliveryResult

FIXTURES = pathlib.Path(__file__).resolve().parent.parent / "fixtures"
LABELS = ["positive", "negative", "neutral"]
NAMES = {"11": "Sara", "12": "Omar"}


class DeliveryNote2079Test(unittest.TestCase):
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
            "delivery-note2079", "classification", LABELS, "label_studio", result
        )
        if batch_id is None:
            raise AssertionError("clean import made no batch")
        self.batch_id = batch_id

    def deliver(self, note: str) -> DeliveryResult:
        return make_delivery(
            self.store,
            self.batch_id,
            "csv",
            exclude_unfinished=True,
            note=note,
            created_by="Lead2079",
        )

    def test_huge_note_refused_named_nothing_recorded(self) -> None:
        with self.assertRaises(StoreError) as ctx:
            self.deliver("n" * 50001)
        message = str(ctx.exception)
        self.assertIn("50001", message)
        self.assertIn("50000", message)
        self.assertEqual(self.store.list_deliveries(self.batch_id), [])
        self.assertEqual(self.store.list_delivery_versions(self.batch_id), [])

    def test_note_at_limit_stored_whole_then_huge_note_not_ignored(self) -> None:
        delivery = self.deliver("n" * 50000)
        self.assertEqual(len(delivery["note"]), 50000)
        # Same state again: the already-delivered path must still
        # refuse an over-limit note instead of silently dropping it.
        with self.assertRaises(StoreError) as ctx:
            self.deliver("n" * 50001)
        self.assertIn("50001", str(ctx.exception))
        deliveries = self.store.list_deliveries(self.batch_id)
        self.assertEqual(len(deliveries), 1)
        self.assertEqual(len(deliveries[0]["note"]), 50000)

    def test_record_delivery_direct_huge_note_refused(self) -> None:
        with self.assertRaises(StoreError) as ctx:
            self.store.record_delivery(
                self.batch_id,
                "csv",
                "x.csv",
                b"x",
                0,
                [],
                note="n" * 50001,
                created_by="Lead2079",
            )
        self.assertIn("50001", str(ctx.exception))
        self.assertEqual(self.store.list_deliveries(self.batch_id), [])
        self.assertEqual(self.store.list_delivery_versions(self.batch_id), [])

    def test_correction_near_cap_new_fact_not_partially_applied(self) -> None:
        # new_fact within its own 50,000 cap must not make the
        # correction apply, then refuse on an internally composed
        # delivery note that embeds the whole fact.
        store = Store(":memory:")
        self.addCleanup(store.close)
        lines = ["id,text"] + [f"{i},msg {i}" for i in range(1, 4)]
        result = parse_csv("\n".join(lines) + "\n", LABELS)
        batch_id, _ = store.create_batch_from_import(
            "corr-note", "classification", LABELS, "csv", result
        )
        if batch_id is None:
            raise AssertionError("clean import made no batch")
        first, _ = store.add_labeler("First")
        second, _ = store.add_labeler("Second")
        store.assign_batch(batch_id, [first["id"], second["id"]], 3)
        for labeler in (first, second):
            for assignment in store.assignments_for_labeler(labeler["id"]):
                if assignment["batch_id"] == batch_id:
                    store.submit(
                        assignment["id"],
                        [{"label": "positive", "bbox": None, "coord": None}],
                    )
        make_delivery(store, batch_id, "csv", created_by="Lead")
        item = store.list_items(batch_id)[0]
        outcome = correct_final(
            store,
            item["id"],
            [{"label": "negative", "bbox": None, "coord": None}],
            "f" * 49970,
            "short reason",
            "Lead",
        )
        self.assertEqual(outcome["version_no"], 2)
        self.assertEqual(store.final_snapshot(item["id"])["final"]["label"], "negative")
        for delivery in store.list_deliveries(batch_id):
            self.assertLessEqual(len(delivery["note"] or ""), 50000)


if __name__ == "__main__":
    unittest.main()
