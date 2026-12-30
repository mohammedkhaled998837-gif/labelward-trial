"""Median quality gate decisions per batch beside the register.

Hand-calculated first: Alpha5054 records 3 gate decisions
(correct, withdraw, restore), Beta5054 records 1 (withdraw),
Gamma5054 records 2 (correct, withdraw), and a quiet batch with
a standing gate but no recorded decision stays outside. Sorted
counts 1/2/3, so the median is the middle count, 2.00, beside
Decisions 6 on the printed register and on every CSV row
(``median_quality_gate_decisions_per_batch``). Adding Delta5054
with 4 recorded decisions makes the counts 1/2/3/4, so the even
median is (2+3)/2 = 2.50 beside Decisions 10. With no decision
at all the median is undefined, never zero, and the CSV is the
header only, carrying the new column last.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.import_csv import parse_csv
from labelward.pages.quality_gate_decisions_print import (
    median_quality_gate_decisions_per_batch,
)
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class QualityGateMedianDecisionsTest(unittest.TestCase):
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
        self.assertIn("Median quality gate decisions per batch: undefined", sheet)
        status, raw = day.get("/quality-gate/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][-2], "median_quality_gate_decisions_per_batch")
        self.assertEqual(rows[0][-1], "median_all_quality_gate_decisions_per_actor")

        alpha = self.batch("Alpha5054")
        gate = store.add_quality_gate(alpha, "agreement", "80", "Lead5054")
        store.correct_quality_gate(
            alpha, gate, "agreement", "85", "bar raised", "Mona5054"
        )
        store.withdraw_quality_gate(alpha, gate, "not judged", "Karim5054")
        store.restore_quality_gate(alpha, gate, "judge again", "Dana5054")
        beta = self.batch("Beta5054")
        other = store.add_quality_gate(beta, "agreement", "70", "Lead5054")
        store.withdraw_quality_gate(beta, other, "gate dropped", "Lina5054")
        gamma = self.batch("Gamma5054")
        third = store.add_quality_gate(gamma, "completion", "90", "Lead5054")
        store.correct_quality_gate(
            gamma, third, "completion", "95", "bar raised", "Omar5054"
        )
        store.withdraw_quality_gate(gamma, third, "not judged", "Sara5054")
        quiet = self.batch("Quiet5054")
        store.add_quality_gate(quiet, "agreement", "60", "Lead5054")

        status, sheet = day.get("/quality-gate/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 6", sheet)
        self.assertIn("Median quality gate decisions per batch: 2.00", sheet)
        status, raw = day.get("/quality-gate/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(rows[0][-2], "median_quality_gate_decisions_per_batch")
        self.assertEqual(rows[0][-1], "median_all_quality_gate_decisions_per_actor")
        self.assertEqual(len(rows), 7)
        self.assertEqual([row[-2] for row in rows[1:]], ["2.00"] * 6)
        # Six named actors record one decision each, so the
        # per-actor median is 1.00 on every row.
        self.assertEqual([row[-1] for row in rows[1:]], ["1.00"] * 6)

        delta = self.batch("Delta5054")
        fourth = store.add_quality_gate(delta, "agreement", "75", "Lead5054")
        store.correct_quality_gate(
            delta, fourth, "agreement", "80", "bar raised", "Mona5054"
        )
        store.withdraw_quality_gate(delta, fourth, "not judged", "Karim5054")
        store.restore_quality_gate(delta, fourth, "judge again", "Dana5054")
        fifth = store.add_quality_gate(delta, "completion", "85", "Lead5054")
        store.withdraw_quality_gate(delta, fifth, "gate dropped", "Lina5054")

        status, sheet = day.get("/quality-gate/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 10", sheet)
        self.assertIn("Median quality gate decisions per batch: 2.50", sheet)
        status, raw = day.get("/quality-gate/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 11)
        self.assertEqual([row[-2] for row in rows[1:]], ["2.50"] * 10)
        # Mona, Karim, Dana and Lina now record two each and Omar
        # and Sara one each: sorted 1/1/2/2/2/2, median 2.00.
        self.assertEqual([row[-1] for row in rows[1:]], ["2.00"] * 10)

    def test_median_unit_counts(self) -> None:
        def entry(name: str) -> dict[str, str]:
            return {
                "batch_name": name,
                "basis": "agreement",
                "old_value": "80%",
                "new_value": "85%",
                "reason": "bar raised",
                "actor": "Lead5054",
                "created_at": "2026-12-30T00:00:00+00:00",
            }

        entries = [entry("A")] * 7 + [entry("B")] + [entry("C")] * 7
        entries += [entry("D")] * 12
        self.assertEqual(median_quality_gate_decisions_per_batch(entries), Fraction(7))
        self.assertEqual(
            median_quality_gate_decisions_per_batch(
                [entry("A")] * 2 + [entry("B")] * 9 + [entry("C")] * 4
            ),
            Fraction(4),
        )
        self.assertEqual(
            median_quality_gate_decisions_per_batch(
                [entry("A")] * 3 + [entry("B")] * 4
            ),
            Fraction(7, 2),
        )
        self.assertIsNone(median_quality_gate_decisions_per_batch([]))


if __name__ == "__main__":
    unittest.main()
