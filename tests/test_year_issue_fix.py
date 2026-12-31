"""Year issue: then = issued children, now/delta named.

Correction and January rework after child issue must not block the
year; excluded/detection finals stay out of classification finals;
deliveries count versions; send-backs belong to event months. A
delivered batch cannot be sent back quietly (README section 7): the
send-back in this scenario is on a separate, undelivered batch.
"""

from __future__ import annotations

import csv
import json
import os
import unittest
from typing import TYPE_CHECKING

from labelward import exporters
from labelward.importers import parse_csv
from labelward.store import Store, StoreError

if TYPE_CHECKING:
    from labelward.store_batches_assign import LabelerQueueRow
    from labelward.store_batches_types import ItemRow
    from labelward.store_periods_issue_types import IssuedPeriodRow

LABELS = ["positive", "negative", "neutral"]


def batch(
    store: Store,
    name: str,
    date: str,
    answers: list[tuple[str | None, str | None, str | None]],
    task_type: str = "classification",
) -> tuple[int, dict[str, ItemRow], dict[tuple[str, str], LabelerQueueRow]]:
    lines = ["id,text"] + [f"{i},msg {i}" for i in range(1, len(answers) + 1)]
    result = parse_csv("\n".join(lines) + "\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, task_type, LABELS, "csv", result, recorded_date=date
    )
    if batch_id is None:
        raise AssertionError("batch import created no batch")
    sara, omar = store._labeler_id("Sara"), store._labeler_id("Omar")
    store.assign_batch(
        batch_id,
        [sara] if task_type == "detection" else [sara, omar],
        0 if task_type == "detection" else len(answers),
    )
    by_key = {}
    for labeler in store.list_labelers():
        for a in store.assignments_for_labeler(labeler["id"]):
            if a["batch_id"] == batch_id:
                by_key[(a["external_id"], labeler["name"])] = a
    items = {i["external_id"]: i for i in store.list_items(batch_id)}
    for index, (s_label, o_label, adjudicated) in enumerate(answers, 1):
        for who, label in (("Sara", s_label), ("Omar", o_label)):
            if label is None:
                continue
            ann = [
                {
                    "label": label,
                    "bbox": [1, 1, 2, 2] if task_type == "detection" else None,
                    "coord": "pixels" if task_type == "detection" else None,
                }
            ]
            store.submit(by_key[(str(index), who)]["id"], ann)
        if adjudicated:
            store.adjudicate(
                items[str(index)]["id"],
                [{"label": adjudicated, "bbox": None, "coord": None}],
                "Lead decision.",
                "Lead",
            )
    return batch_id, items, by_key


class YearIssueFixTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.store.add_labeler("Sara")
        self.store.add_labeler("Omar")
        self.store.set_fiscal_start_month(4, actor="Lead")

    def tearDown(self) -> None:
        self.store.close()

    def issue(
        self, level: str, period: str, date: str = "2028-04-01"
    ) -> IssuedPeriodRow:
        issued = self.store.issue_period(
            level, period, issuer="Lead", issued_date=date, note="close"
        )
        if issued is None:
            self.fail(f"issuing {level} {period} returned no period")
        return issued

    def test_year_then_now_delta_and_event_attribution(self) -> None:
        store = self.store
        april, april_items, _ = batch(
            store,
            "Apr",
            "2027-04-10",
            [
                ("positive", "positive", None),
                ("positive", "negative", "negative"),
                ("positive", "positive", None),
            ],
        )
        store.exclude_item(april_items["3"]["id"], "Duplicate.", "Lead")
        exporters.make_delivery(store, april, "csv", created_by="Lead")
        exporters.make_delivery(store, april, "label_studio", created_by="Lead")
        for month in ("2027-04", "2027-05", "2027-06"):
            self.issue("month", month, "2027-07-01")
        q1 = self.issue("quarter", "2027-04", "2027-07-02")
        # Excluded agreed final is not a classification final; two
        # files of one version count as one delivery version.
        self.assertEqual(q1["totals"]["imported"], 3)
        self.assertEqual(q1["totals"]["delivered"], 2)
        self.assertEqual(q1["totals"]["excluded"], 1)
        self.assertEqual(q1["totals"]["final_total"], 2)
        self.assertEqual(q1["totals"]["final_counts"], {"agreed": 1, "adjudicated": 1})
        self.assertEqual(q1["totals"]["per_label_final"]["positive"], 1)
        self.assertEqual(q1["totals"]["delivery_versions"], 1)
        alpha_then = q1["totals"]["pooled_original"]["alpha"]

        september, _, _ = batch(
            store,
            "SepDet",
            "2027-09-10",
            [("positive", None, None)],
            task_type="detection",
        )
        store.accept_all_singles(september, "Lead", "Boxes checked.")
        exporters.make_delivery(store, september, "csv", created_by="Lead")
        for month in ("2027-07", "2027-08", "2027-09"):
            self.issue("month", month, "2027-10-01")
        q2 = self.issue("quarter", "2027-07", "2027-10-02")
        self.assertEqual(q2["totals"]["final_total"], 0)
        self.assertEqual(q2["totals"]["final_counts"], {})
        split = {r["project"]: r for r in q2["totals"]["project_split"]}
        self.assertEqual(split["Total"]["detection_delivered"], 1)
        self.assertEqual(split["Total"]["finals_single"], 0)
        self.assertEqual(split["Total"]["classification_finals"], 0)

        october, _, oct_assignments = batch(
            store, "Oct", "2027-10-10", [("positive", "positive", None)]
        )
        exporters.make_delivery(store, october, "csv", created_by="Lead")
        # Delivered finals are frozen: sending one back is refused by
        # name, pointing at Correct delivered final, and nothing
        # changes (README section 7).
        with self.assertRaisesRegex(
            StoreError, "has been delivered.*Correct delivered final"
        ):
            store.request_rework(
                oct_assignments[("1", "Omar")]["id"],
                "Recheck.",
                "Lead",
                recorded_date="2027-10-15",
            )
        self.assertEqual(
            store.get_assignment(oct_assignments[("1", "Omar")]["id"])["status"],
            "submitted",
        )
        # The send-back whose event months this test tracks is on a
        # separate October batch that has not been delivered.
        _, _, oct_assignments = batch(
            store, "OctRework", "2027-10-11", [("positive", "positive", None)]
        )
        store.request_rework(
            oct_assignments[("1", "Omar")]["id"],
            "Recheck.",
            "Lead",
            recorded_date="2027-10-15",
        )
        # October correction of the April final, after Q1 issued.
        exporters.correct_final(
            store,
            april_items["2"]["id"],
            [{"label": "positive", "bbox": None, "coord": None}],
            new_fact="Customer confirmed.",
            reason="Old final wrong.",
            corrected_by="Lead",
            recorded_date="2027-10-20",
        )
        issued_months = {
            month: self.issue("month", month, "2028-01-05")
            for month in ("2027-10", "2027-11", "2027-12")
        }
        q3 = self.issue("quarter", "2027-10", "2028-01-06")
        self.assertEqual(
            (
                q3["totals"]["rework_sent_back"],
                q3["totals"]["rework_reworked"],
                q3["totals"]["rework_still_open"],
            ),
            (1, 0, 1),
        )
        # Issued November carries the October send-back still open;
        # the live month page sums batches created in November and
        # is a different report (README section 8).
        november = issued_months["2027-11"]["totals"]
        self.assertEqual(
            (
                november["rework_sent_back"],
                november["rework_reworked"],
                november["rework_still_open"],
            ),
            (0, 0, 1),
        )

        store.submit(
            oct_assignments[("1", "Omar")]["id"],
            [{"label": "positive", "bbox": None, "coord": None}],
            recorded_date="2028-01-15",
        )
        for month in ("2028-01", "2028-02", "2028-03"):
            self.issue("month", month, "2028-04-01")
        q4 = self.issue("quarter", "2028-01", "2028-04-02")
        self.assertEqual(
            (
                q4["totals"]["rework_sent_back"],
                q4["totals"]["rework_reworked"],
                q4["totals"]["rework_still_open"],
            ),
            (0, 1, 0),
        )

        year = self.issue("year", "2027-04", "2028-04-03")
        totals = year["totals"]
        self.assertEqual(totals["imported"], 6)
        self.assertEqual(
            totals["delivered"]
            + totals["ready"]
            + totals["excluded"]
            + totals["unlabeled"],
            6,
        )
        # Then: sum of issued quarters, before the correction. The
        # October rework task was still out when its quarter issued,
        # so it had no final then: positive = April 1 + October
        # delivered 1 = 2, negative 1. Now the correction moves
        # negative to positive and the rework returns positive:
        # positive 4, negative 0, delta +2 / -1.
        self.assertEqual(totals["per_label_final"]["positive"], 2)
        self.assertEqual(totals["per_label_final"]["negative"], 1)
        self.assertEqual(totals["delivery_versions"], 3)
        self.assertEqual(
            (
                totals["rework_sent_back"],
                totals["rework_reworked"],
                totals["rework_still_open"],
            ),
            (1, 1, 0),
        )
        self.assertAlmostEqual(totals["pooled_original"]["alpha"], alpha_then)
        payload = json.loads(year["report_json"].decode("utf-8"))
        now = payload["now_totals"]
        self.assertEqual(now["per_label_final"]["positive"], 4)
        self.assertEqual(now["per_label_final"]["negative"], 0)
        self.assertEqual(now["delivery_versions"], 4)
        delta = {d["measure"]: d for d in payload["delta_lines"]}
        self.assertEqual(delta["final positive"]["delta"], 2)
        self.assertEqual(delta["final negative"]["delta"], -1)
        self.assertEqual(delta["delivery_versions"]["delta"], 1)
        self.assertIn("Customer confirmed", delta["final positive"]["cause"])
        self.assertIn("Then / now / delta", year["report_md"].decode("utf-8"))

    def test_march_margins_match_finals(self) -> None:
        path = os.path.join(
            os.path.dirname(__file__), "..", "fixtures", "annual", "margins.csv"
        )
        with open(path, newline="", encoding="utf-8") as handle:
            march = [
                r for r in csv.DictReader(handle) if r["calendar_month"] == "2028-03"
            ][0]
        self.assertEqual(
            [
                int(march[k])
                for k in ("answers_positive", "answers_negative", "answers_neutral")
            ],
            [8, 4, 0],
        )


if __name__ == "__main__":
    unittest.main()
