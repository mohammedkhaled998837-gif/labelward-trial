"""Delivered-report and blank-reason regressions.

The delivered quality report (Markdown and its JSON twin) must name the
single-labeled tasks, state the rework answers and how many send-backs
are still open, and carry task ids in the per-labeler confusion lists.
A blank adjudication reason must keep the lead on the task's
adjudication page with the disagreement queue intact.
"""

from __future__ import annotations

import json
import pathlib
import unittest
import urllib.parse
from typing import TYPE_CHECKING

from labelward import exporters
from labelward.importers import parse_label_studio
from labelward.store import Store
from tests.http_helper import HttpDay

if TYPE_CHECKING:
    from labelward.store_batches_assign import LabelerQueueRow
    from labelward.store_batches_types import ItemRow

FIXTURES = pathlib.Path(__file__).resolve().parent.parent / "fixtures"
LABELS = ["positive", "negative", "neutral"]
NAMES = {"11": "سارة (Sara)", "12": "عمر (Omar)"}
ADJUDICATIONS = {
    "5": ("negative", "A week with no reply is a complaint, not a neutral statement."),
    "6": ("negative", "Double charge with no refund is a complaint."),
    "7": ("positive", "Explicit thanks and praise for the employee."),
    "8": ("negative", "A broken export button is a defect report, i.e. negative."),
}
REWORK_NOTE = "Your neutral label on tasks 5, 6 and 7 missed a complaint or praise."
REWORK_ANSWERS = {"5": "negative", "6": "negative", "7": "positive"}


def import_clean(store: Store) -> int:
    content = (FIXTURES / "clean/label-studio-export.json").read_text(encoding="utf-8")
    result = parse_label_studio(
        content, LABELS, annotator_map=NAMES, date_field="received_date"
    )
    batch_id: int | None
    batch_id, _ = store.create_batch_from_import(
        "support-messages-december",
        "classification",
        LABELS,
        "label_studio",
        result,
    )
    if batch_id is None:
        raise AssertionError("clean import created no batch")
    return batch_id


def run_day_to_delivery(
    store: Store,
) -> tuple[int, dict[str, ItemRow], dict[str, LabelerQueueRow]]:
    """Adjudicate, send back, rework, accept singles: delivery state."""
    batch_id = import_clean(store)
    items = {i["external_id"]: i for i in store.list_items(batch_id)}
    for external_id, (label, reason) in ADJUDICATIONS.items():
        store.adjudicate(
            items[external_id]["id"],
            [{"label": label, "bbox": None, "coord": None}],
            reason,
            "QA lead",
        )
    labelers = {entry["name"]: entry for entry in store.list_labelers()}
    omar_assignments = {
        a["external_id"]: a
        for a in store.assignments_for_labeler(labelers["عمر (Omar)"]["id"])
    }
    for external_id in ("5", "6", "7"):
        store.request_rework(
            omar_assignments[external_id]["id"], REWORK_NOTE, "QA lead"
        )
    for external_id, label in REWORK_ANSWERS.items():
        store.submit(
            omar_assignments[external_id]["id"],
            [{"label": label, "bbox": None, "coord": None}],
        )
    for external_id in ("11", "12"):
        store.accept_single(
            items[external_id]["id"],
            "QA lead",
            "Single label accepted as final by the QA lead.",
        )
    return batch_id, items, omar_assignments


class QualityReportStopTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.batch_id, self.items, self.omar_assignments = run_day_to_delivery(
            self.store
        )
        self.report = exporters.quality_report(self.store, self.batch_id).decode(
            "utf-8"
        )
        self.payload = json.loads(
            exporters.quality_report_json(self.store, self.batch_id)
        )

    def tearDown(self) -> None:
        self.store.close()

    def test_single_labeled_tasks_are_named(self) -> None:
        self.assertIn(
            "Single-labeled (accepted by the QA lead): 2 (tasks 11, 12)",
            self.report,
        )
        self.assertIn("Task 11", self.report)
        self.assertIn("Task 12", self.report)
        singles = {
            entry["external_id"]: entry
            for entry in self.payload["single_labeled_tasks"]
        }
        self.assertEqual(sorted(singles), ["11", "12"])
        self.assertEqual(singles["11"]["final_label"], "positive")
        self.assertEqual(singles["12"]["final_label"], "negative")
        self.assertEqual(singles["11"]["labeler_name"], "سارة (Sara)")
        self.assertEqual(singles["12"]["labeler_name"], "عمر (Omar)")
        self.assertEqual(singles["11"]["accepted_by"], "QA lead")

    def test_rework_answers_and_none_still_open(self) -> None:
        self.assertIn("3 sent back, 3 reworked, 0 still open", self.report)
        for external_id, label in REWORK_ANSWERS.items():
            self.assertIn(f"Task {external_id} back to عمر (Omar)", self.report)
            self.assertIn(f"rework answer: `{label}`", self.report)
        self.assertEqual(self.payload["rework_still_open"], 0)
        answers = {
            row["external_id"]: row["rework_answer_label"]
            for row in self.payload["rework"]
        }
        self.assertEqual(answers, REWORK_ANSWERS)

    def test_rework_answer_survives_a_later_correction(self) -> None:
        # Omar corrects task 5 again after rework; the report must still
        # state the answer he gave for the send-back, not the later one.
        self.store.submit(
            self.omar_assignments["5"]["id"],
            [{"label": "neutral", "bbox": None, "coord": None}],
        )
        payload = json.loads(exporters.quality_report_json(self.store, self.batch_id))
        answers = {
            row["external_id"]: row["rework_answer_label"] for row in payload["rework"]
        }
        self.assertEqual(answers["5"], "negative")

    def test_confusion_lists_carry_task_ids(self) -> None:
        self.assertIn(
            "chose `neutral` 1 time(s) when the final label was `negative` (task 8)",
            self.report,
        )
        self.assertIn(
            "chose `neutral` 2 time(s) when the final label was "
            "`negative` (tasks 5, 6)",
            self.report,
        )
        self.assertIn(
            "chose `neutral` 1 time(s) when the final label was `positive` (task 7)",
            self.report,
        )
        original = {p["name"]: p for p in self.payload["per_labeler_original"]}
        self.assertEqual(
            original["سارة (Sara)"]["confusion"],
            [{"final": "negative", "chose": "neutral", "count": 1, "task_ids": ["8"]}],
        )
        self.assertEqual(
            original["عمر (Omar)"]["confusion"],
            [
                {
                    "final": "negative",
                    "chose": "neutral",
                    "count": 2,
                    "task_ids": ["5", "6"],
                },
                {
                    "final": "positive",
                    "chose": "neutral",
                    "count": 1,
                    "task_ids": ["7"],
                },
            ],
        )


class OpenReworkReportTest(unittest.TestCase):
    def test_still_open_count_and_no_answer_yet(self) -> None:
        store = Store(":memory:")
        try:
            batch_id = import_clean(store)
            items = {i["external_id"]: i for i in store.list_items(batch_id)}
            for external_id, (label, reason) in ADJUDICATIONS.items():
                store.adjudicate(
                    items[external_id]["id"],
                    [{"label": label, "bbox": None, "coord": None}],
                    reason,
                    "QA lead",
                )
            labelers = {entry["name"]: entry for entry in store.list_labelers()}
            omar_assignments = {
                a["external_id"]: a
                for a in store.assignments_for_labeler(labelers["عمر (Omar)"]["id"])
            }
            store.request_rework(omar_assignments["5"]["id"], REWORK_NOTE, "QA lead")
            report = exporters.quality_report(store, batch_id).decode("utf-8")
            self.assertIn("1 sent back, 0 reworked, 1 still open", report)
            self.assertIn("still open; no rework answer yet", report)
            payload = json.loads(exporters.quality_report_json(store, batch_id))
            self.assertEqual(payload["rework_still_open"], 1)
            self.assertIsNone(payload["rework"][0]["rework_answer_label"])
        finally:
            store.close()


class BlankAdjudicationReasonHttpTest(unittest.TestCase):
    def test_refusal_stays_on_the_adjudication_page(self) -> None:
        day = HttpDay()
        try:
            batch_id = import_clean(day.store)
            items = {i["external_id"]: i for i in day.store.list_items(batch_id)}
            item_id = items["5"]["id"]
            # No Referer: the refusal must not dump the lead on the home
            # page; it returns to task 5's adjudication page.
            status, _, location = day.post_form(
                f"/item/{item_id}/adjudicate",
                {"final_label": "negative", "reason": "", "adjudicator": "QA lead"},
            )
            self.assertEqual(status, 303)
            if location is None:
                self.fail("blank-reason refusal returned no Location")
            self.assertTrue(location.startswith(f"/item/{item_id}?err="), location)
            self.assertIn("reason is blank", urllib.parse.unquote_plus(location))
            _, page = day.follow(location)
            self.assertIn("Task 5", page)
            self.assertIn("Final label: <strong>none yet", page)
            self.assertIn("Save adjudication", page)
            # The disagreement queue is intact: task 5 still waits there.
            _, queue = day.get(f"/batch/{batch_id}/disagreements")
            self.assertIn(f'href="/item/{item_id}">5</a>', queue)
            self.assertIn("not adjudicated yet", queue)
            self.assertIsNone(day.store.item_state(item_id)["final"])
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
