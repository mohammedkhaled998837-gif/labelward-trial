"""Median acceptance decisions per actor beside the batch register.

Hand-calculated first: Alpha5191 accepts 3 single labels,
Beta5191 one and Gamma5191 two in the same batch.
Counts sorted 1/2/3, so the median is 2.00 beside
Acceptance decisions 6, on the printed register and every
CSV row. Adding Delta5191 with 4 acceptances makes counts
1/2/3/4 and the even median (2+3)/2 = 2.50 beside
Acceptance decisions 10. A batch with no acceptance is
undefined, never 0, CSV header only.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.importers import parse_csv
from labelward.pages.acceptance_decisions_print import (
    median_acceptance_decisions_per_actor,
)
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def make_batch(day: HttpDay, name: str) -> int:
    lines = ["id,text"] + [f"t-{n},task {n}" for n in range(1, 11)]
    result = parse_csv("\n".join(lines) + "\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = day.store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    return int(batch_id)


class AcceptanceMedianTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.main = make_batch(self.day, "Acceptance median main")
        self.empty = make_batch(self.day, "Acceptance median empty")
        sara, _ = self.store.add_labeler("Sara5191")
        self.store.assign_batch(self.main, [sara["id"]], 0)
        for assignment in self.store.assignments_for_labeler(sara["id"]):
            self.store.submit(assignment["id"], [{"label": "positive"}])
        self.items = [item["id"] for item in self.store.list_items(self.main)]
        self.next_item = 0

    def tearDown(self) -> None:
        self.day.close()

    def _accept(self, actor: str, count: int) -> None:
        for _ in range(count):
            self.store.accept_single(
                self.items[self.next_item], actor, "single label stands"
            )
            self.next_item += 1

    def _csv_rows(self, batch_id: int) -> list[list[str]]:
        status, raw = self.day.get(f"/batch/{batch_id}/acceptance-decisions.csv")
        self.assertEqual(status, 200)
        return list(csv.reader(io.StringIO(raw)))

    def test_empty_undefined(self) -> None:
        status, sheet = self.day.get(f"/batch/{self.empty}/acceptance-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Acceptance decisions 0", sheet)
        self.assertIn("Median acceptance decisions per actor: undefined", sheet)
        self.assertEqual(
            self._csv_rows(self.empty),
            [
                [
                    "detail",
                    "accepted_by",
                    "when",
                    "median_acceptance_decisions_per_actor",
                ]
            ],
        )

    def test_median_odd_then_even(self) -> None:
        self._accept("Alpha5191", 3)
        self._accept("Beta5191", 1)
        self._accept("Gamma5191", 2)

        status, sheet = self.day.get(f"/batch/{self.main}/acceptance-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Acceptance decisions 6", sheet)
        self.assertIn("Median acceptance decisions per actor: 2.00", sheet)
        rows = self._csv_rows(self.main)
        self.assertEqual(rows[0][-1], "median_acceptance_decisions_per_actor")
        self.assertEqual([r[-1] for r in rows[1:]], ["2.00"] * 6)

        self._accept("Delta5191", 4)

        status, sheet = self.day.get(f"/batch/{self.main}/acceptance-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Acceptance decisions 10", sheet)
        self.assertIn("Median acceptance decisions per actor: 2.50", sheet)
        rows = self._csv_rows(self.main)
        self.assertEqual([r[-1] for r in rows[1:]], ["2.50"] * 10)

    def test_unit_unrecorded_actor_outside(self) -> None:
        def entry(actor: str | None) -> dict[str, object]:
            return {"actor": actor}

        self.assertIsNone(median_acceptance_decisions_per_actor([]))
        self.assertIsNone(
            median_acceptance_decisions_per_actor([entry(None), entry("  ")])
        )
        self.assertEqual(
            median_acceptance_decisions_per_actor(
                [entry("Alpha5191"), entry("Alpha5191"), entry(None)]
            ),
            Fraction(2),
        )


if __name__ == "__main__":
    unittest.main()
