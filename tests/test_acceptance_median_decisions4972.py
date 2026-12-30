"""Median acceptance decisions per batch beside the register.

Hand-calculated first: batch Alpha4972 records 3 acceptance
decisions (accept t-1, accept t-2, undo t-2) and batch Beta4972
records 1 (accept t-1), so the per-batch counts are 3 and 1 and
the median is (1 + 3) / 2 = 2.00 on the batch screen, the
printable register and every CSV row. A batch with no recorded
decision is not invented as a zero, and with no decision at all
the median is undefined, never 0. Unit counts 7/1/4 sort to
1/4/7, median 4; counts 1/4 give the even median 2.50.
"""

import csv
import io
import unittest
from fractions import Fraction
from typing import cast

from labelward.import_csv import parse_csv
from labelward.pages.all_acceptance_decisions_print import (
    median_acceptance_decisions_per_batch,
)
from labelward.store_work_manage import AcceptanceDecisionRow3981
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def entries(counts: dict[str, int]) -> list[AcceptanceDecisionRow3981]:
    rows: list[AcceptanceDecisionRow3981] = []
    for name, count in counts.items():
        for _ in range(count):
            rows.append(
                cast(
                    AcceptanceDecisionRow3981,
                    {
                        "kind": "accepted_single",
                        "batch_name": name,
                        "detail": "task t-1",
                        "actor": "Lead4972",
                        "created_at": "2027-01-01T00:00:00+00:00",
                    },
                )
            )
    return rows


class AcceptanceMedianDecisions4972Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def batch(self, name: str) -> tuple[int, dict[str, int]]:
        result = parse_csv("id,text\nt-1,one\nt-2,two\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        sara, _ = self.store.add_labeler(f"Sara-{name}")
        omar, _ = self.store.add_labeler(f"Omar-{name}")
        self.store.assign_batch(batch_id, [sara["id"], omar["id"]], 0)
        items = {
            row["external_id"]: row["id"] for row in self.store.list_items(batch_id)
        }
        for external in ("t-1", "t-2"):
            assignment = self.store.db.execute(
                "SELECT id FROM assignments WHERE item_id = ?",
                (items[external],),
            ).fetchone()
            self.store.submit(int(assignment["id"]), [{"label": "positive"}])
        return batch_id, items

    def test_median_unit_counts(self) -> None:
        self.assertEqual(
            median_acceptance_decisions_per_batch(
                entries({"A4972": 7, "B4972": 1, "C4972": 4})
            ),
            Fraction(4),
        )
        self.assertEqual(
            median_acceptance_decisions_per_batch(entries({"A4972": 1, "B4972": 4})),
            Fraction(5, 2),
        )
        self.assertIsNone(median_acceptance_decisions_per_batch([]))

    def test_median_on_screen_print_and_csv(self) -> None:
        status, sheet = self.day.get("/acceptance-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Median acceptance decisions per batch: undefined", sheet)

        batch_a, items_a = self.batch("Alpha4972")
        _, items_b = self.batch("Beta4972")
        self.batch("Quiet4972")
        self.store.accept_single(items_a["t-1"], "Lead4972", "clear")
        self.store.accept_single(items_a["t-2"], "Mona4972", "clear")
        self.assertTrue(self.store.undo_accept_single(items_a["t-2"], "Karim4972"))
        self.store.accept_single(items_b["t-1"], "Dana4972", "checked")

        status, page = self.day.get(f"/batch/{batch_a}")
        self.assertEqual(status, 200)
        self.assertIn("Median acceptance decisions per batch: 2.00", page)

        status, sheet = self.day.get("/acceptance-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 4", sheet)
        self.assertIn("Median acceptance decisions per batch: 2.00", sheet)

        status, raw = self.day.get("/acceptance-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            [
                "action",
                "batch",
                "detail",
                "by",
                "when",
                "median_acceptance_decisions_per_batch",
                "median_all_acceptance_decisions_per_actor",
            ],
        )
        self.assertEqual(len(rows), 5)
        self.assertEqual([row[5] for row in rows[1:]], ["2.00"] * 4)
        self.assertEqual([row[6] for row in rows[1:]], ["1.00"] * 4)


if __name__ == "__main__":
    unittest.main()
