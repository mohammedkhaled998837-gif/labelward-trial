"""Median withdrawn-label decisions per actor across batches.

Hand first: Alpha5289 withdraws 3, Beta5289 1, Gamma5289 2
across two batches; counts sorted 1/2/3, median 2.00 beside
Decisions 6. Delta5289 with 4 makes 1/2/3/4, median 2.50
beside Decisions 10. Empty undefined, CSV header only.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.import_csv import parse_csv
from labelward.pages.all_withdrawn_label_decisions_print import (
    median_all_withdrawn_label_decisions_per_actor,
)
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class AllWithdrawnMedianActor5289Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def batch(self, name: str, actors: list[str]) -> None:
        rows = "id,text\n" + "".join(f"t-{i},x{i}\n" for i in range(1, 8))
        result = parse_csv(rows, LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        labeler, _ = self.store.add_labeler(name + " labeler")
        self.store.assign_batch(batch_id, [labeler["id"]], 0)
        assignments = [
            row["id"]
            for row in self.store.assignments_for_labeler(labeler["id"])
            if row["batch_id"] == batch_id
        ]
        for assignment_id in assignments:
            self.store.submit(assignment_id, [{"label": "positive"}])
        for assignment_id, actor in zip(assignments, actors, strict=False):
            self.assertTrue(self.store.withdraw_label(assignment_id, actor))

    def test_median_per_actor_across_batches(self) -> None:
        status, sheet = self.day.get("/withdrawn-label-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn(
            "Median withdrawn-label decisions per actor across batches: undefined",
            sheet,
        )
        status, raw = self.day.get("/withdrawn-label-decisions.csv")
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows,
            [
                [
                    "batch",
                    "detail",
                    "by",
                    "when",
                    "median_withdrawn_label_decisions_per_batch",
                    "median_all_withdrawn_label_decisions_per_actor",
                ]
            ],
        )

        self.batch("First5289", ["Alpha5289", "Alpha5289", "Beta5289"])
        self.batch("Second5289", ["Alpha5289", "Gamma5289", "Gamma5289"])
        status, sheet = self.day.get("/withdrawn-label-decisions/print")
        self.assertIn("Decisions 6", sheet)
        self.assertIn(
            "Median withdrawn-label decisions per actor across batches: 2.00",
            sheet,
        )
        status, raw = self.day.get("/withdrawn-label-decisions.csv")
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 7)
        self.assertTrue(all(row[-1] == "2.00" for row in rows[1:]))

        self.batch("Third5289", ["Delta5289"] * 4)
        status, sheet = self.day.get("/withdrawn-label-decisions/print")
        self.assertIn("Decisions 10", sheet)
        self.assertIn(
            "Median withdrawn-label decisions per actor across batches: 2.50",
            sheet,
        )
        status, raw = self.day.get("/withdrawn-label-decisions.csv")
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 11)
        self.assertTrue(all(row[-1] == "2.50" for row in rows[1:]))

    def test_unrecorded_actor_outside(self) -> None:
        def entry(actor: str | None) -> dict[str, object]:
            return {"actor": actor}

        entries = [entry("A")] * 3 + [entry("B")] + [entry("C")] * 2
        entries += [entry(None), entry(""), entry("  ")]
        self.assertEqual(
            median_all_withdrawn_label_decisions_per_actor(entries),
            Fraction(2),
        )
        self.assertIsNone(median_all_withdrawn_label_decisions_per_actor([entry(None)]))
        self.assertIsNone(median_all_withdrawn_label_decisions_per_actor([]))


if __name__ == "__main__":
    unittest.main()
