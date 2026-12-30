"""NULL quality gate actor stays outside the per-actor median.

Hand-calculated first: named actors A and B record one decision
each, counts 1,1, so the median is 1; a NULL actor and a blank
actor record no named actor and stay outside, never counted as an
invented actor named "None". With only NULL/blank actors the
median is undefined (None), never 0. On the printed register the
NULL row prints an empty By cell
and an empty by field in CSV, never an actor named "None".
"""

import unittest
from fractions import Fraction
from typing import cast

from labelward.import_csv import parse_csv
from labelward.pages.quality_gate_decisions_print import (
    median_all_quality_gate_decisions_per_actor,
)
from labelward.store_quality_gate import GateDecisionRow
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def entry(actor: str | None) -> GateDecisionRow:
    return cast(
        GateDecisionRow,
        {
            "batch_name": "Alpha5653",
            "basis": "agreement",
            "old_value": "80",
            "new_value": "85",
            "reason": "bar raised",
            "actor": actor,
            "created_at": "2026-12-30T00:00:00+00:00",
        },
    )


class QualityGateActorNoneTest(unittest.TestCase):
    def test_null_and_blank_actor_outside_median(self) -> None:
        # A=1, B=1 -> median 1; NULL and blank outside.
        entries = [entry("A"), entry(None), entry("B"), entry("  ")]
        self.assertEqual(
            median_all_quality_gate_decisions_per_actor(entries),
            Fraction(1),
        )
        self.assertIsNone(
            median_all_quality_gate_decisions_per_actor([entry(None), entry("")])
        )

    def test_null_actor_row_prints_not_recorded(self) -> None:
        day = HttpDay()
        try:
            store = day.store
            result = parse_csv("id,text\nt-1,one\n", LABELS)
            self.assertFalse(result["errors"])
            batch_id, _ = store.create_batch_from_import(
                "Alpha5653", "classification", LABELS, "csv", result
            )
            assert isinstance(batch_id, int)
            gate = store.add_quality_gate(batch_id, "agreement", "80", "Lead5653")
            store.correct_quality_gate(
                batch_id, gate, "agreement", "85", "bar raised", "Lead5653"
            )
            store.withdraw_quality_gate(batch_id, gate, "not judged", "Dana5653")
            store.restore_quality_gate(batch_id, gate, "judge again", "Mona5653")
            # Legacy database: history table predates the NOT NULL
            # actor constraint and holds a NULL actor row.
            store.db.executescript(
                "ALTER TABLE quality_gate_history "
                "RENAME TO quality_gate_history_new;"
                "CREATE TABLE quality_gate_history ("
                "id INTEGER PRIMARY KEY, entry_id INTEGER, "
                "old_value TEXT, new_value TEXT, reason TEXT, "
                "actor TEXT, created_at TEXT);"
                "INSERT INTO quality_gate_history SELECT * "
                "FROM quality_gate_history_new;"
                "DROP TABLE quality_gate_history_new;"
                "UPDATE quality_gate_history SET actor = NULL "
                "WHERE actor = 'Mona5653';"
            )
            store.db.commit()

            events = store.list_quality_gate_decision_events()
            self.assertEqual(
                sorted(e["actor"] for e in events),
                ["", "Dana5653", "Lead5653"],
            )
            # Lead=1, Dana=1 -> median 1.00; NULL outside.
            self.assertEqual(
                median_all_quality_gate_decisions_per_actor(events),
                Fraction(1),
            )
            status, sheet = day.get("/quality-gate/decisions/print")
            self.assertEqual(status, 200)
            self.assertIn('<td dir="auto"></td>', sheet)
            self.assertNotIn(">None<", sheet)
            status, raw = day.get("/quality-gate/decisions.csv")
            self.assertEqual(status, 200)
            self.assertIn("judge again,,", raw)
            self.assertIn(",3.00,1.00", raw)
            self.assertNotIn(",None,", raw)
            self.assertIn(
                "Median quality gate decisions per actor across batches: 1.00",
                sheet,
            )
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
