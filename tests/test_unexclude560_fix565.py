"""Undoing an exclusion after delivery, and ids beyond sqlite int64.

A delivered batch's exclusion is part of the frozen delivery counts
(imported = delivered + excluded). Undoing it afterwards left the task
in a dead state: it could not be submitted, accepted, or re-excluded
(all refused by the delivered guard) and re-delivery was blocked
awaiting labels, with no screen recovery. The undo must be refused by
name, like excluding a delivered task already is, and nothing changes.

A numeric id larger than sqlite's int64 cannot exist, so every screen
must answer 404 for it, not 500.
"""

from __future__ import annotations

import unittest
import urllib.parse
from typing import TYPE_CHECKING

from labelward import exporters
from labelward.importers import parse_csv
from labelward.store import Store, StoreError
from tests.http_helper import HttpDay

if TYPE_CHECKING:
    from labelward.export_delivery import DeliveryResult
    from labelward.store_batches_types import ItemRow
    from labelward.store_common import Annotation

LABELS = ["up", "down"]
HUGE = "99999999999999999999"  # beyond sqlite int64


def ann(label: str) -> list[Annotation]:
    return [{"label": label, "bbox": None, "coord": None}]


def make_batch(store: Store, name: str, count: int) -> int:
    lines = ["id,text"] + [f"5650{i},task {i}" for i in range(1, count + 1)]
    result = parse_csv("\n".join(lines) + "\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    if not isinstance(batch_id, int):
        raise AssertionError("clean import created no batch")
    return batch_id


def delivered_batch(
    store: Store,
) -> tuple[int, dict[str, ItemRow], DeliveryResult]:
    """3 tasks: two agreed finals delivered, one excluded by decision."""
    mona, _ = store.add_labeler("Mona565")
    omar, _ = store.add_labeler("Omar565")
    batch = make_batch(store, "frozen565", 3)
    store.assign_batch(batch, [mona["id"], omar["id"]], 2)
    items = {i["external_id"]: i for i in store.list_items(batch)}
    for labeler in store.list_labelers():
        for a in store.assignments_for_labeler(labeler["id"]):
            if a["batch_id"] == batch and a["external_id"] != "56503":
                store.submit(a["id"], ann("up"))
    store.exclude_item(items["56503"]["id"], "duplicate565", "Lead565")
    delivery = exporters.make_delivery(store, batch, "csv", created_by="Lead565")
    return batch, items, delivery


class UnexcludeAfterDelivery565Test(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)
        self.batch, self.items, self.delivery = delivered_batch(self.store)

    def test_unexclude_after_delivery_refused_named_nothing_changed(self) -> None:
        item = self.items["56503"]
        with self.assertRaises(StoreError) as ctx:
            self.store.unexclude_item(item["id"], None)
        message = str(ctx.exception)
        self.assertIn("delivered", message)
        self.assertIn("56503", message)
        self.assertIn("duplicate565", message)
        self.assertIn("Lead565", message)
        # The exclusion, and the frozen delivery, are untouched.
        state = self.store.item_state(item["id"])
        self.assertIsNotNone(state["exclusion"])
        deliveries = self.store.list_deliveries(self.batch)
        self.assertEqual(len(deliveries), 1)
        self.assertEqual(deliveries[0]["sha256"], self.delivery["sha256"])
        self.assertEqual(
            self.store.get_delivery(deliveries[0]["id"])["content"],
            self.delivery["content"],
        )
        # Re-delivering the same state is not blocked awaiting labels:
        # counts still reconcile 3 = 2 delivered + 1 excluded.
        again = exporters.make_delivery(
            self.store, self.batch, "csv", created_by="Lead565"
        )
        self.assertEqual(again["delivered_count"], 2)
        self.assertEqual(again["excluded_count"], 1)

    def test_unexclude_before_delivery_still_works(self) -> None:
        batch = make_batch(self.store, "open565", 1)
        item = self.store.list_items(batch)[0]
        self.store.exclude_item(item["id"], "held565", "Lead565")
        self.assertTrue(self.store.unexclude_item(item["id"], "Lead565"))
        self.assertIsNone(self.store.item_state(item["id"])["exclusion"])


class HugeId565HttpTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.addCleanup(self.day.close)

    def test_huge_id_get_routes_are_404_not_500(self) -> None:
        for path in (
            f"/batch/{HUGE}",
            f"/batch/{HUGE}/items",
            f"/batch/{HUGE}/disagreements",
            f"/batch/{HUGE}/quality",
            f"/batch/{HUGE}/deliver",
            f"/item/{HUGE}",
            f"/labeler/{HUGE}",
            f"/assignment/{HUGE}",
            f"/delivery/{HUGE}/download",
            f"/import-report/{HUGE}",
            f"/training/{HUGE}",
            f"/period-report/{HUGE}.md",
        ):
            status, _ = self.day.get(path)
            self.assertEqual(status, 404, path)
        # The largest id sqlite can hold is a plain not-found too.
        status, _ = self.day.get("/batch/9223372036854775807")
        self.assertEqual(status, 404)

    def test_huge_id_post_is_404_not_500(self) -> None:
        status, _, _ = self.day.post_form(
            f"/item/{HUGE}/unexclude", {"actor": "Lead565"}
        )
        self.assertEqual(status, 404)

    def test_unexclude_after_delivery_refused_on_screen(self) -> None:
        batch, items, _ = delivered_batch(self.day.store)
        item = items["56503"]
        status, _, location = self.day.post_form(
            f"/item/{item['id']}/unexclude", {}, referer=f"/item/{item['id']}"
        )
        self.assertEqual(status, 303)
        if location is None:
            self.fail("unexclude refusal gave no redirect location")
        error = urllib.parse.unquote(location)
        self.assertIn("delivered", error)
        self.assertIn("duplicate565", error)
        self.assertIsNotNone(self.day.store.item_state(item["id"])["exclusion"])


if __name__ == "__main__":
    unittest.main()
