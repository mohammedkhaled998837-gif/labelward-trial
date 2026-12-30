"""Median label-change decisions per actor across batches.

Hand-calculated first: Lead5261 records 3 label-change decisions
across two batches, Dana5261 records 2 and Mona5261 records 1, so
the per-actor counts sort to 1/2/3 and the median is 2.00 beside
Decisions 6 on the printable register and every CSV row. Adding
Delta5261 with 4 decisions makes the counts 1/2/3/4 and the even
median (2 + 3) / 2 = 2.50 beside Decisions 10. A decision with no
recorded actor stays outside, an actor with no recorded decision
is not invented as a zero, and with no named actor at all the
median is undefined, never 0. Unit counts 7/1/7/12 sort to
1/7/7/12, median 7.
"""

import csv
import io
import unittest
from fractions import Fraction
from typing import cast

from labelward.importers import parse_csv
from labelward.pages.all_label_change_decisions_print import (
    median_all_label_change_decisions_per_actor,
)
from labelward.store_admin_labels import LabelChangeDecisionRow4030
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def entries(counts: dict[str | None, int]) -> list[LabelChangeDecisionRow4030]:
    rows: list[LabelChangeDecisionRow4030] = []
    for actor, count in counts.items():
        for _ in range(count):
            rows.append(
                cast(
                    LabelChangeDecisionRow4030,
                    {
                        "kind": "label_added",
                        "batch_name": "Batch5261",
                        "detail": "extra5261",
                        "actor": actor,
                        "created_at": "2027-01-01T00:00:00+00:00",
                    },
                )
            )
    return rows


class AllLabelChangeMedianActor5261Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def batch(self, name: str) -> int:
        result = parse_csv("id,text\nt-1,one\nt-2,two\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        return int(batch_id)

    def test_median_beside_register_and_csv(self) -> None:
        status, sheet = self.day.get("/label-change-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn(
            "Median label-change decisions per actor across batches: undefined",
            sheet,
        )
        status, raw = self.day.get("/label-change-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows,
            [
                [
                    "action",
                    "batch",
                    "detail",
                    "by",
                    "when",
                    "median_label_change_decisions_per_batch",
                    "median_all_label_change_decisions_per_actor",
                ]
            ],
        )

        alpha = self.batch("Alpha5261")
        beta = self.batch("Beta5261")
        self.store.add_label(alpha, "extra5261", "Lead5261")
        self.store.rename_label(alpha, "negative", "neutral5261", "Lead5261")
        self.store.add_label(beta, "maybe5261", "Lead5261")
        self.store.add_label(alpha, "other5261", "Dana5261")
        self.store.rename_label(beta, "positive", "yes5261", "Dana5261")
        self.store.remove_label(alpha, "extra5261", "Mona5261")

        status, sheet = self.day.get("/label-change-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 6", sheet)
        self.assertIn(
            "Median label-change decisions per actor across batches: 2.00",
            sheet,
        )
        status, raw = self.day.get("/label-change-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1 + 6)
        self.assertEqual(rows[0][-1], "median_all_label_change_decisions_per_actor")
        self.assertTrue(all(row[-1] == "2.00" for row in rows[1:]))

        gamma = self.batch("Gamma5261")
        self.store.add_label(gamma, "one5261", "Delta5261")
        self.store.add_label(gamma, "two5261", "Delta5261")
        self.store.rename_label(gamma, "positive", "yes5261", "Delta5261")
        self.store.remove_label(gamma, "one5261", "Delta5261")
        status, sheet = self.day.get("/label-change-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 10", sheet)
        self.assertIn(
            "Median label-change decisions per actor across batches: 2.50",
            sheet,
        )
        status, raw = self.day.get("/label-change-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1 + 10)
        self.assertTrue(all(row[-1] == "2.50" for row in rows[1:]))

    def test_median_unit_edges(self) -> None:
        self.assertIsNone(median_all_label_change_decisions_per_actor([]))
        self.assertIsNone(
            median_all_label_change_decisions_per_actor(
                entries({None: 2, "": 1, "   ": 3})
            )
        )
        self.assertEqual(
            median_all_label_change_decisions_per_actor(
                entries(
                    {
                        "Alpha5261": 7,
                        "Beta5261": 1,
                        "Gamma5261": 7,
                        "Delta5261": 12,
                        None: 5,
                        "": 2,
                        "   ": 1,
                    }
                )
            ),
            Fraction(7),
        )
        self.assertEqual(
            median_all_label_change_decisions_per_actor(
                entries({"Alpha5261": 3, "Beta5261": 4})
            ),
            Fraction(7, 2),
        )
        self.assertEqual(
            median_all_label_change_decisions_per_actor(entries({"Alpha5261": 5})),
            Fraction(5),
        )


if __name__ == "__main__":
    unittest.main()
