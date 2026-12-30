"""Correct-final and text-limit guards.

1. correct-final on a task that was never delivered (blank, excluded
   as unfinished in v1) created a final and delivery v2, bypassing
   adjudication/accept-single. Only a final frozen in the current
   delivery version may be corrected.
2. Huge texts (100427 chars) stored full with no named limit:
   training name/bar_name/created_by, fiscal actor/reason, period
   issuer, project withdraw actor/reason, correction withdraw
   reason/actor, labeler left reason/recorded_by. Names/actors cap
   at 300 like every other name; reasons at 50000 like the
   adjudication reason; the refusal names length and limit.
3. Also: raw int() errors unnamed the field on several POSTs, and
   assigning a batch to a withdrawn project never said "withdrawn".
"""

from __future__ import annotations

import unittest
import urllib.parse
from collections.abc import Callable
from typing import TYPE_CHECKING

from labelward import exporters
from labelward.importers import parse_csv
from labelward.store import Store, StoreError
from tests.http_helper import HttpDay

if TYPE_CHECKING:
    from labelward.store_batches_assign import LabelerQueueRow
    from labelward.store_batches_labelers import LabelerRow
    from labelward.store_batches_types import ItemRow
    from labelward.store_common import Annotation

LABELS = ["up", "down"]
HUGE = "x" * 100427


def ann(label: str) -> list[Annotation]:
    return [{"label": label, "bbox": None, "coord": None}]


def make_batch(store: Store, name: str = "Batch434", count: int = 3) -> int:
    lines = ["id,text"] + [f"4340{i},task {i}" for i in range(1, count + 1)]
    result = parse_csv("\n".join(lines) + "\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    if not isinstance(batch_id, int):
        raise AssertionError(f"import of {name!r} created no batch")
    return batch_id


def delivered_batch(store: Store) -> tuple[int, dict[str, ItemRow]]:
    """43401/43402 agreed finals delivered v1; 43403 blank excluded."""
    ana, _ = store.add_labeler("Ana434")
    ben, _ = store.add_labeler("Ben434")
    batch_id = make_batch(store)
    store.assign_batch(batch_id, [ana["id"], ben["id"]], 3)
    by_key = {}
    for labeler in (ana, ben):
        for a in store.assignments_for_labeler(labeler["id"]):
            by_key[(a["external_id"], labeler["name"])] = a
    for external, label in (("43401", "up"), ("43402", "down")):
        for name in ("Ana434", "Ben434"):
            store.submit(by_key[(external, name)]["id"], ann(label))
    exporters.make_delivery(
        store, batch_id, "csv", exclude_unfinished=True, created_by="Lead434"
    )
    items = {i["external_id"]: i for i in store.list_items(batch_id)}
    return batch_id, items


class CorrectUndeliveredTest(unittest.TestCase):
    store: Store
    batch_id: int
    items: dict[str, ItemRow]

    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.batch_id, self.items = delivered_batch(self.store)

    def tearDown(self) -> None:
        self.store.close()

    def test_correct_final_on_never_delivered_blank_refused(self) -> None:
        blank = self.items["43403"]
        for call in (exporters.preview_final_correction, exporters.correct_final):
            with self.assertRaises(StoreError) as ctx:
                call(
                    self.store,
                    blank["id"],
                    ann("down"),
                    "fact434",
                    "reason434",
                    "Lead434",
                )
            self.assertIn("43403", str(ctx.exception))
            self.assertIn("no delivered final", str(ctx.exception))
        state = self.store.item_state(blank["id"])
        self.assertIsNone(state["final"])
        versions = self.store.list_delivery_versions(self.batch_id)
        self.assertEqual([v["version_no"] for v in versions], [1])
        self.assertEqual(self.store.list_final_corrections(self.batch_id), [])

    def test_correct_final_on_delivered_task_still_works(self) -> None:
        item = self.items["43401"]
        correction = exporters.correct_final(
            self.store, item["id"], ann("down"), "fact434", "reason434", "Lead434"
        )
        self.assertEqual(correction["previous_label"], "up")
        self.assertEqual(correction["new_label"], "down")
        versions = self.store.list_delivery_versions(self.batch_id)
        self.assertEqual([v["version_no"] for v in versions], [1, 2])


class HugeTextTest(unittest.TestCase):
    store: Store
    labeler: LabelerRow

    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.labeler, _ = self.store.add_labeler("Ana434")

    def tearDown(self) -> None:
        self.store.close()

    def assert_capped(
        self, limit: int, fn: Callable[..., object], *args: object, **kwargs: object
    ) -> None:
        with self.assertRaises(StoreError) as ctx:
            fn(*args, **kwargs)
        self.assertIn("100427", str(ctx.exception))
        self.assertIn(str(limit), str(ctx.exception))

    def test_training_name_bar_created_by_capped(self) -> None:
        for name, bar, by in (
            (HUGE, "bar", "Lead"),
            ("s", HUGE, "Lead"),
            ("s", "bar", HUGE),
        ):
            self.assert_capped(
                300,
                self.store.create_training_session,
                self.labeler["id"],
                name,
                bar,
                50,
                by,
            )
        self.assertEqual(self.store.list_training_sessions(), [])

    def test_fiscal_actor_and_reason_capped(self) -> None:
        self.assert_capped(300, self.store.set_fiscal_start_month, 4, HUGE)
        self.assertIsNone(self.store.fiscal_start_month())
        self.store.set_fiscal_start_month(4, "Lead434")
        self.assert_capped(
            50000, self.store.set_fiscal_start_month, 5, "Lead434", reason=HUGE
        )
        self.assertEqual(self.store.fiscal_start_month(), 4)

    def test_period_issuer_capped(self) -> None:
        self.assert_capped(
            300,
            self.store.issue_period,
            "month",
            "2026-12",
            HUGE,
            "2027-01-05",
            note="n434",
        )
        self.assertEqual(self.store.list_issued_periods(), [])

    def test_project_withdraw_actor_reason_capped(self) -> None:
        project = self.store.create_project("Proj434", "Lead434")
        self.assert_capped(
            300, self.store.withdraw_project, project["id"], HUGE, "why434"
        )
        self.assert_capped(
            50000, self.store.withdraw_project, project["id"], "Lead434", HUGE
        )
        self.assertIsNone(self.store.get_project(project["id"])["withdrawn_at"])

    def test_correction_withdraw_reason_actor_capped(self) -> None:
        self.assert_capped(
            50000, self.store.withdraw_final_correction, 999434, HUGE, "Lead434"
        )
        self.assert_capped(
            300, self.store.withdraw_final_correction, 999434, "why434", HUGE
        )

    def test_labeler_left_reason_recorded_by_capped(self) -> None:
        self.assert_capped(
            50000, self.store.mark_labeler_left, self.labeler["id"], HUGE, "Lead434"
        )
        self.assert_capped(
            300, self.store.mark_labeler_left, self.labeler["id"], "why434", HUGE
        )
        self.assertEqual(self.store.get_labeler(self.labeler["id"])["status"], "active")

    def test_assign_batch_to_withdrawn_project_names_withdrawn(self) -> None:
        project = self.store.create_project("Gone434", "Lead434")
        self.store.withdraw_project(project["id"], "Lead434", "closed434")
        batch_id = make_batch(self.store, name="Assign434", count=1)
        with self.assertRaises(StoreError) as ctx:
            self.store.assign_batch_project(
                batch_id, f"existing:{project['id']}", "Lead434", "move434"
            )
        self.assertIn("withdrawn", str(ctx.exception))
        self.assertIn("Gone434", str(ctx.exception))


class RawIntFieldTest(unittest.TestCase):
    day: HttpDay
    store: Store
    labeler: LabelerRow
    batch_id: int
    assignment: LabelerQueueRow

    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.labeler, _ = self.store.add_labeler("Ana434")
        self.batch_id = make_batch(self.store, count=1)
        self.store.assign_batch(self.batch_id, [self.labeler["id"]], 0)
        self.assignment = self.store.assignments_for_labeler(self.labeler["id"])[0]

    def tearDown(self) -> None:
        self.day.close()

    def assert_named(self, path: str, fields: dict[str, str], what: str) -> None:
        status, body, location = self.day.post_form(path, fields)
        text = body + urllib.parse.unquote(location or "")
        self.assertNotIn("invalid literal", text, (path, text))
        self.assertIn(what, text, (path, text))

    def test_raw_int_fields_named(self) -> None:
        self.assert_named("/labelers/remove", {"labeler_id": "abc434"}, "labeler id")
        self.assert_named(
            f"/assignment/{self.assignment['id']}/reassign",
            {"labeler_id": "abc434"},
            "labeler id",
        )
        self.assert_named(
            f"/batch/{self.batch_id}/assign",
            {"labeler_id": "abc434", "overlap_count": "0"},
            "labeler id",
        )
        self.assert_named(
            "/errors/cause",
            {
                "labeler_id": "abc434",
                "chose": "up",
                "final": "down",
                "cause_id": "1",
                "actor": "Lead434",
            },
            "labeler id",
        )
        self.assert_named(
            "/training",
            {
                "labeler_id": "abc434",
                "name": "s434",
                "bar_name": "b434",
                "bar_percent": "50",
                "created_by": "Lead434",
            },
            "labeler id",
        )
        self.assert_named(
            "/training",
            {
                "labeler_id": str(self.labeler["id"]),
                "batch_id": "abc434",
                "name": "s434",
                "bar_name": "b434",
                "bar_percent": "50",
                "created_by": "Lead434",
            },
            "batch id",
        )


if __name__ == "__main__":
    unittest.main()
