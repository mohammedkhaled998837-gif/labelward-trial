"""Median adjudication decisions per actor across batches.

Hand-calculated first: Lead5251 records 3 adjudication decisions
across two batches (adjudicate, adjudicate, undo), Dana5251
records 2 and Mona5251 records 1, so the per-actor counts sort to
1/2/3 and the median is 2.00 beside Decisions 6 on the printable
register and every CSV row. Adding Delta5251 with 4 decisions
makes the counts 1/2/3/4 and the even median (2 + 3) / 2 = 2.50
beside Decisions 10. A decision with no recorded actor stays
outside, an actor with no recorded decision is not invented as a
zero, and with no named actor at all the median is undefined,
never 0. Unit counts 7/1/7/12 sort to 1/7/7/12, median 7.
"""

import csv
import io
import unittest
from fractions import Fraction
from typing import cast

from labelward.importers import parse_csv
from labelward.pages.all_adjudication_decisions_print import (
    median_all_adjudication_decisions_per_actor,
)
from labelward.store_work_manage import AdjudicationDecisionRow3994
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def entries(counts: dict[str | None, int]) -> list[AdjudicationDecisionRow3994]:
    rows: list[AdjudicationDecisionRow3994] = []
    for actor, count in counts.items():
        for _ in range(count):
            rows.append(
                cast(
                    AdjudicationDecisionRow3994,
                    {
                        "kind": "adjudicated",
                        "batch_name": "Batch5251",
                        "detail": "task t-1",
                        "actor": actor,
                        "created_at": "2027-01-01T00:00:00+00:00",
                    },
                )
            )
    return rows


class AllAdjudicationMedianActor5251Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def batch(self, name: str) -> dict[str, int]:
        result = parse_csv("id,text\nt-1,one\nt-2,two\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        return {
            row["external_id"]: row["id"] for row in self.store.list_items(batch_id)
        }

    def adjudicate(self, item_id: int, actor: str) -> None:
        self.store.adjudicate(
            item_id,
            [{"label": "positive", "bbox": None, "coord": None}],
            "clear",
            actor,
        )

    def test_median_unit_counts(self) -> None:
        self.assertEqual(
            median_all_adjudication_decisions_per_actor(
                entries({"A5251": 7, "B5251": 1, "C5251": 7, "D5251": 12, None: 5})
            ),
            Fraction(7),
        )
        self.assertEqual(
            median_all_adjudication_decisions_per_actor(
                entries({"A5251": 3, "B5251": 4})
            ),
            Fraction(7, 2),
        )
        self.assertIsNone(median_all_adjudication_decisions_per_actor([]))
        self.assertIsNone(
            median_all_adjudication_decisions_per_actor(entries({None: 2, "  ": 1}))
        )

    def test_median_on_print_and_csv(self) -> None:
        status, sheet = self.day.get("/adjudication-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn(
            "Median adjudication decisions per actor across batches: undefined",
            sheet,
        )
        status, raw = self.day.get("/adjudication-decisions.csv")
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
                    "median_adjudication_decisions_per_batch",
                    "median_all_adjudication_decisions_per_actor",
                ]
            ],
        )

        items_a = self.batch("Alpha5251")
        items_b = self.batch("Beta5251")
        self.adjudicate(items_a["t-1"], "Lead5251")
        self.adjudicate(items_a["t-2"], "Lead5251")
        self.assertTrue(self.store.undo_adjudication(items_a["t-2"], "Lead5251"))
        self.adjudicate(items_b["t-1"], "Dana5251")
        self.adjudicate(items_b["t-2"], "Dana5251")
        items_c = self.batch("Gamma5251")
        self.adjudicate(items_c["t-1"], "Mona5251")

        status, sheet = self.day.get("/adjudication-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 6", sheet)
        self.assertIn(
            "Median adjudication decisions per actor across batches: 2.00",
            sheet,
        )

        status, raw = self.day.get("/adjudication-decisions.csv")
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
                "median_adjudication_decisions_per_batch",
                "median_all_adjudication_decisions_per_actor",
            ],
        )
        self.assertEqual(len(rows), 7)
        self.assertEqual([row[6] for row in rows[1:]], ["2.00"] * 6)

        self.adjudicate(items_c["t-2"], "Delta5251")
        self.assertTrue(self.store.undo_adjudication(items_c["t-2"], "Delta5251"))
        self.adjudicate(items_c["t-2"], "Delta5251")
        self.assertTrue(self.store.undo_adjudication(items_c["t-2"], "Delta5251"))

        status, sheet = self.day.get("/adjudication-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 10", sheet)
        self.assertIn(
            "Median adjudication decisions per actor across batches: 2.50",
            sheet,
        )
        status, raw = self.day.get("/adjudication-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 11)
        self.assertEqual([row[6] for row in rows[1:]], ["2.50"] * 10)


if __name__ == "__main__":
    unittest.main()
