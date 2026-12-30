"""Printable quality gate decisions register and CSV.

Hand-calculated first: batch A agreement gate 80% set by
"=Lead <3966>" and completion gate 90%; the agreement gate is
corrected to 85% by Mona3966 with reason "=client <3966> raised
bar", the completion gate is withdrawn by Karim3966 and restored by
Dana3966, and batch B's agreement gate is withdrawn by Lina3966.
The register is Decisions 4 = corrected 1 + withdrawn 2 + restored
1, newest first, each row naming the batch, the gate basis as
recorded now, the old and new values, the reason, and who decided.
Empty is Decisions 0 named, CSV header only. Markup is escaped and
CSV formula cells are escaped.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class QualityGateDecisionsPrintTest(unittest.TestCase):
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

    def test_register_counts_newest_first_and_csv(self) -> None:
        store, day = self.store, self.day
        status, sheet = day.get("/quality-gate/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable quality gate decisions", sheet)
        self.assertIn("Decisions 0", sheet)
        self.assertIn("No quality gate decision has been recorded", sheet)
        self.assertNotIn("<form", sheet)
        self.assertNotIn("<input", sheet)
        status, raw = day.get("/quality-gate/decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)

        batch_a = self.batch("gate-a3966")
        agreement = store.add_quality_gate(batch_a, "agreement", "80", "=Lead <3966>")
        completion = store.add_quality_gate(batch_a, "completion", "90", "Lead")
        store.correct_quality_gate(
            batch_a,
            agreement,
            "agreement",
            "85",
            "=client <3966> raised bar",
            "Mona3966",
        )
        store.withdraw_quality_gate(
            batch_a, completion, "completion not judged", "Karim3966"
        )
        store.restore_quality_gate(
            batch_a, completion, "judge completion again", "Dana3966"
        )
        batch_b = self.batch("gate-b3966")
        other = store.add_quality_gate(batch_b, "agreement", "70", "Lead")
        store.withdraw_quality_gate(batch_b, other, "gate dropped", "Lina3966")

        status, screen = day.get(f"/batch/{batch_a}/quality-gate")
        self.assertEqual(status, 200)
        self.assertIn("/quality-gate/decisions/print", screen)
        self.assertIn("/quality-gate/decisions.csv", screen)

        status, sheet = day.get("/quality-gate/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 4", sheet)
        self.assertIn("Corrected 1", sheet)
        self.assertIn("Withdrawn 2", sheet)
        self.assertIn("Restored 1", sheet)
        self.assertIn("gate-a3966", sheet)
        self.assertIn("gate-b3966", sheet)
        self.assertIn("agreement 80% -&gt; agreement 85%", sheet)
        self.assertIn("=client &lt;3966&gt; raised bar", sheet)
        self.assertNotIn("<3966>", sheet)
        self.assertNotIn("<form", sheet)
        # Newest first: Lina3966, Dana3966, Karim3966, Mona3966.
        positions = [
            sheet.index(name)
            for name in ("Lina3966", "Dana3966", "Karim3966", "Mona3966")
        ]
        self.assertEqual(positions, sorted(positions))

        status, raw = day.get("/quality-gate/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            [
                "action",
                "batch",
                "basis",
                "old_value",
                "new_value",
                "reason",
                "by",
                "when",
                "median_quality_gate_decisions_per_batch",
                "median_all_quality_gate_decisions_per_actor",
            ],
        )
        self.assertEqual(len(rows), 5)
        # Batch A records 3 decisions, batch B records 1, so the
        # median per batch is (1+3)/2 = 2.00 on every row.
        self.assertEqual([r[8] for r in rows[1:]], ["2.00"] * 4)
        # Mona, Karim, Dana and Lina record one decision each, so
        # the per-actor median is 1.00 on every row.
        self.assertEqual([r[9] for r in rows[1:]], ["1.00"] * 4)
        self.assertEqual(
            [r[0] for r in rows[1:]],
            [
                "withdrawn",
                "restored",
                "withdrawn",
                "corrected",
            ],
        )
        self.assertEqual(rows[4][3], "agreement 80%")
        self.assertEqual(rows[4][4], "agreement 85%")
        self.assertEqual(rows[4][5], "'=client <3966> raised bar")
        self.assertEqual(rows[1][6], "Lina3966")


if __name__ == "__main__":
    unittest.main()
