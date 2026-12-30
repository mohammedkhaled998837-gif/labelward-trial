"""Median quality gate decisions per actor across batches.

Hand-calculated first: Lead5333 records 3 quality gate decisions
across two batches (correct and withdraw on Alpha5333, withdraw on
Beta5333), Dana5333 records 2 (restore on each), and Mona5333
records 1 (correct on Beta5333). Sorted actor counts 1/2/3, so the
median is the middle count, 2.00, beside Decisions 6 on the printed
register and on every CSV row
(``median_all_quality_gate_decisions_per_actor``), distinct from
the per-batch median 3.00 (Alpha5333 and Beta5333 record 3 each).
Adding Delta5333 with 4 recorded decisions all by one more actor
makes the actor counts 1/2/3/4, so the even median is
(2+3)/2 = 2.50 beside Decisions 10. With no decision at all the
median is undefined, never zero, and the CSV is the header only,
carrying the new column last.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.import_csv import parse_csv
from labelward.pages.quality_gate_decisions_print import (
    median_all_quality_gate_decisions_per_actor,
)
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class AllQualityGateMedianActorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def batch(self, name: str) -> int:
        result = parse_csv("id,text\nt-1,one\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        return batch_id

    def test_median_beside_register_and_csv(self) -> None:
        store, day = self.store, self.day
        status, sheet = day.get("/quality-gate/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn(
            "Median quality gate decisions per actor across batches: undefined",
            sheet,
        )
        status, raw = day.get("/quality-gate/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1)
        self.assertEqual(len(rows[0]), 10)
        self.assertEqual(rows[0][-1], "median_all_quality_gate_decisions_per_actor")

        alpha = self.batch("Alpha5333")
        gate = store.add_quality_gate(alpha, "agreement", "80", "Lead5333")
        store.correct_quality_gate(
            alpha, gate, "agreement", "85", "bar raised", "Lead5333"
        )
        store.withdraw_quality_gate(alpha, gate, "not judged", "Lead5333")
        store.restore_quality_gate(alpha, gate, "judge again", "Dana5333")
        beta = self.batch("Beta5333")
        other = store.add_quality_gate(beta, "agreement", "70", "Lead5333")
        store.withdraw_quality_gate(beta, other, "gate dropped", "Lead5333")
        store.restore_quality_gate(beta, other, "judge again", "Dana5333")
        store.correct_quality_gate(
            beta, other, "agreement", "75", "bar raised", "Mona5333"
        )

        status, sheet = day.get("/quality-gate/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 6", sheet)
        self.assertIn("Median quality gate decisions per batch: 3.00", sheet)
        self.assertIn(
            "Median quality gate decisions per actor across batches: 2.00",
            sheet,
        )
        status, raw = day.get("/quality-gate/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0][-2:],
            [
                "median_quality_gate_decisions_per_batch",
                "median_all_quality_gate_decisions_per_actor",
            ],
        )
        self.assertEqual(len(rows), 7)
        self.assertEqual([row[-2] for row in rows[1:]], ["3.00"] * 6)
        self.assertEqual([row[-1] for row in rows[1:]], ["2.00"] * 6)

        delta = self.batch("Delta5333")
        fourth = store.add_quality_gate(delta, "agreement", "75", "Lead5333")
        store.correct_quality_gate(
            delta, fourth, "agreement", "80", "bar raised", "Karl5333"
        )
        store.withdraw_quality_gate(delta, fourth, "not judged", "Karl5333")
        store.restore_quality_gate(delta, fourth, "judge again", "Karl5333")
        store.correct_quality_gate(
            delta, fourth, "agreement", "82", "bar raised", "Karl5333"
        )

        status, sheet = day.get("/quality-gate/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 10", sheet)
        self.assertIn(
            "Median quality gate decisions per actor across batches: 2.50",
            sheet,
        )
        status, raw = day.get("/quality-gate/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 11)
        self.assertEqual([row[-1] for row in rows[1:]], ["2.50"] * 10)

    def test_median_unit_counts(self) -> None:
        def entry(actor: str) -> dict[str, str]:
            return {
                "batch_name": "Alpha5333",
                "basis": "agreement",
                "old_value": "80%",
                "new_value": "85%",
                "reason": "bar raised",
                "actor": actor,
                "created_at": "2026-12-30T00:00:00+00:00",
            }

        entries = [entry("A")] * 7 + [entry("B")] + [entry("C")] * 7
        entries += [entry("D")] * 12
        entries += [entry(""), entry("   ")]
        self.assertEqual(
            median_all_quality_gate_decisions_per_actor(entries), Fraction(7)
        )
        self.assertEqual(
            median_all_quality_gate_decisions_per_actor(
                [entry("A")] * 2 + [entry("B")] * 9 + [entry("C")] * 4
            ),
            Fraction(4),
        )
        self.assertEqual(
            median_all_quality_gate_decisions_per_actor(
                [entry("A")] * 3 + [entry("B")] * 4
            ),
            Fraction(7, 2),
        )
        self.assertEqual(
            median_all_quality_gate_decisions_per_actor([entry("A")] * 5),
            Fraction(5),
        )
        self.assertEqual(
            median_all_quality_gate_decisions_per_actor(
                [entry(" A "), entry("A"), entry("B")]
            ),
            Fraction(3, 2),
        )
        self.assertIsNone(median_all_quality_gate_decisions_per_actor([]))
        self.assertIsNone(
            median_all_quality_gate_decisions_per_actor([entry(""), entry(" ")])
        )


if __name__ == "__main__":
    unittest.main()
