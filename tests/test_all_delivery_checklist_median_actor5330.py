"""Median delivery checklist decisions per actor across batches.

Hand first: Lead5330 recorded 3 delivery checklist decisions
across two batches, Dana5330 recorded 2, and Mona5330 recorded
1; sorted 1/2/3, so the median is 2.00 beside Decisions 6.
Delta5330 recording 4 makes sorted 1/2/3/4, so the even median
is (2+3)/2 = 2.50 beside Decisions 10. Empty is undefined and
the CSV is header only, with the actor median as the last column.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.import_csv import parse_csv
from labelward.pages.delivery_checklist_decisions_print import (
    median_all_delivery_checklist_decisions_per_actor,
)
from labelward.store_delivery_checklist import ChecklistDecisionRow
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def row(actor: str) -> ChecklistDecisionRow:
    return {
        "batch_name": "Alpha5330",
        "item": "Sign-off",
        "old_value": "standing",
        "new_value": "withdrawn",
        "reason": "recorded",
        "actor": actor,
        "created_at": "2027-02-10T00:00:00+00:00",
    }


class AllDeliveryChecklistMedianActor5330Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def batch(self, name: str) -> tuple[int, int]:
        result = parse_csv("id,text\nt-1,one\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        item = self.store.add_delivery_checklist_item(
            batch_id, "Sign-off", "Lead5330", "2027-02-10", "missing", "Lead5330"
        )
        return batch_id, item

    def decide(self, batch_id: int, item: int, actors: list[str]) -> None:
        for step, actor in enumerate(actors):
            if step % 2 == 0:
                self.store.withdraw_delivery_checklist_item(
                    batch_id, item, "not needed", actor
                )
            else:
                self.store.restore_delivery_checklist_item(
                    batch_id, item, "needed again", actor
                )

    def test_median_beside_counts_and_csv(self) -> None:
        entries = (
            [row("Alpha5330")] * 7
            + [row("Beta5330")]
            + [row("Gamma5330")] * 7
            + [row("Delta5330")] * 12
            + [row(""), row("   ")]
        )
        self.assertEqual(
            median_all_delivery_checklist_decisions_per_actor(entries),
            Fraction(7),
        )
        self.assertIsNone(median_all_delivery_checklist_decisions_per_actor([]))
        self.assertIsNone(
            median_all_delivery_checklist_decisions_per_actor([row(""), row("  ")])
        )

        status, sheet = self.day.get("/delivery-checklist/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn(
            "Median delivery checklist decisions per actor across batches: undefined",
            sheet,
        )
        status, raw = self.day.get("/delivery-checklist/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows,
            [
                [
                    "action",
                    "batch",
                    "item",
                    "old_value",
                    "new_value",
                    "reason",
                    "by",
                    "when",
                    "median_delivery_checklist_decisions_per_batch",
                    "median_all_delivery_checklist_decisions_per_actor",
                ]
            ],
        )

        alpha, alpha_item = self.batch("Alpha5330")
        self.decide(alpha, alpha_item, ["Lead5330", "Dana5330", "Mona5330"])
        beta, beta_item = self.batch("Beta5330")
        self.decide(beta, beta_item, ["Lead5330", "Dana5330", "Lead5330"])
        status, sheet = self.day.get("/delivery-checklist/decisions/print")
        self.assertIn("Decisions 6", sheet)
        self.assertIn(
            "Median delivery checklist decisions per actor across batches: 2.00",
            sheet,
        )
        status, raw = self.day.get("/delivery-checklist/decisions.csv")
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 7)
        self.assertEqual([r[-1] for r in rows[1:]], ["2.00"] * 6)

        delta, delta_item = self.batch("Delta5330")
        self.decide(delta, delta_item, ["Delta5330"] * 4)
        status, sheet = self.day.get("/delivery-checklist/decisions/print")
        self.assertIn("Decisions 10", sheet)
        self.assertIn(
            "Median delivery checklist decisions per actor across batches: 2.50",
            sheet,
        )
        status, raw = self.day.get("/delivery-checklist/decisions.csv")
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual([r[-1] for r in rows[1:]], ["2.50"] * 10)


if __name__ == "__main__":
    unittest.main()
