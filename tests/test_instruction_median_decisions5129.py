"""Median instruction decisions per actor beside the register.

Hand-calculated first: Alpha5129 creates a set, adds version 2
and activates it (3 decisions); Beta5129 adds version 3 (1);
Gamma5129 withdraws version 3 and adds version 4 (2). Counts
sorted 1/2/3, so the median is 2.00 beside Decisions 6, on the
printed register and every CSV row. Adding Delta5129 with 4
decisions (create, add, activate, add) makes counts 1/2/3/4 and
the even median (2+3)/2 = 2.50 beside Decisions 10. An empty
register is undefined, never 0, CSV header only.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.pages.instruction_decisions_print import (
    median_instruction_decisions_per_actor,
)
from tests.http_helper import HttpDay


class InstructionMedianDecisionsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def _csv_rows(self) -> list[list[str]]:
        status, raw = self.day.get("/instructions/decisions.csv")
        self.assertEqual(status, 200)
        return list(csv.reader(io.StringIO(raw)))

    def test_empty_undefined(self) -> None:
        status, sheet = self.day.get("/instructions/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Median instruction decisions per actor: undefined", sheet)
        rows = self._csv_rows()
        self.assertEqual(
            rows,
            [
                [
                    "action",
                    "detail",
                    "by",
                    "when",
                    "median_instruction_decisions_per_actor",
                ]
            ],
        )

    def test_median_odd_then_even(self) -> None:
        store = self.store
        iset = store.create_instruction_set(
            "Tone5129", ["positive", "negative"], "Tone.", "Alpha5129"
        )
        v2 = store.add_instruction_version(
            iset["id"], "Sarcasm.", "sarcasm", "Alpha5129"
        )
        store.activate_instruction_version(v2["id"], "Alpha5129")
        v3 = store.add_instruction_version(iset["id"], "Mixed.", "mixed", "Beta5129")
        store.withdraw_instruction_version(v3["id"], "Gamma5129", "dup")
        store.add_instruction_version(iset["id"], "Plain.", "plain", "Gamma5129")

        status, sheet = self.day.get("/instructions/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 6", sheet)
        self.assertIn("Median instruction decisions per actor: 2.00", sheet)
        rows = self._csv_rows()
        self.assertEqual(rows[0][-1], "median_instruction_decisions_per_actor")
        self.assertEqual([r[-1] for r in rows[1:]], ["2.00"] * 6)

        other = store.create_instruction_set(
            "Topic5129", ["a", "b"], "Topic.", "Delta5129"
        )
        w2 = store.add_instruction_version(other["id"], "More.", "more", "Delta5129")
        store.activate_instruction_version(w2["id"], "Delta5129")
        store.add_instruction_version(other["id"], "Extra.", "extra", "Delta5129")

        status, sheet = self.day.get("/instructions/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 10", sheet)
        self.assertIn("Median instruction decisions per actor: 2.50", sheet)
        rows = self._csv_rows()
        self.assertEqual([r[-1] for r in rows[1:]], ["2.50"] * 10)

    def test_unit_unrecorded_actor_outside(self) -> None:
        def entry(actor: str | None) -> dict[str, object]:
            return {"actor": actor}

        self.assertIsNone(median_instruction_decisions_per_actor([]))
        self.assertIsNone(
            median_instruction_decisions_per_actor([entry(None), entry("  ")])
        )
        self.assertEqual(
            median_instruction_decisions_per_actor(
                [entry("Alpha5129"), entry("Alpha5129"), entry(None)]
            ),
            Fraction(2),
        )


if __name__ == "__main__":
    unittest.main()
