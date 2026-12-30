"""Median exclusion decisions per actor across batches.

Hand-calculated first: Lead5254 records 3 exclusion decisions
across two batches (exclude, exclude, un-exclude), Dana5254
records 2 and Mona5254 records 1, so the per-actor counts sort
to 1/2/3 and the median is 2.00 beside Decisions 6 on the
printable register and every CSV row. Adding Delta5254 with 4
decisions makes the counts 1/2/3/4 and the even median
(2 + 3) / 2 = 2.50 beside Decisions 10. A decision with no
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
from labelward.pages.all_exclusion_decisions_print import (
    median_all_exclusion_decisions_per_actor,
)
from labelward.store_work_manage import ExclusionDecisionRow4008
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def entries(counts: dict[str | None, int]) -> list[ExclusionDecisionRow4008]:
    rows: list[ExclusionDecisionRow4008] = []
    for actor, count in counts.items():
        for _ in range(count):
            rows.append(
                cast(
                    ExclusionDecisionRow4008,
                    {
                        "kind": "task_excluded",
                        "batch_name": "Batch5254",
                        "detail": "task t-1",
                        "actor": actor,
                        "created_at": "2027-01-01T00:00:00+00:00",
                    },
                )
            )
    return rows


class AllExclusionMedianActor5254Test(unittest.TestCase):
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

    def test_median_unit_counts(self) -> None:
        self.assertEqual(
            median_all_exclusion_decisions_per_actor(
                entries({"A5254": 7, "B5254": 1, "C5254": 7, "D5254": 12, None: 5})
            ),
            Fraction(7),
        )
        self.assertEqual(
            median_all_exclusion_decisions_per_actor(entries({"A5254": 3, "B5254": 4})),
            Fraction(7, 2),
        )
        self.assertIsNone(median_all_exclusion_decisions_per_actor([]))
        self.assertIsNone(
            median_all_exclusion_decisions_per_actor(entries({None: 2, "  ": 1}))
        )

    def test_median_on_print_and_csv(self) -> None:
        status, sheet = self.day.get("/exclusion-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn(
            "Median exclusion decisions per actor across batches: undefined",
            sheet,
        )

        items_a = self.batch("Alpha5254")
        items_b = self.batch("Beta5254")
        self.store.exclude_item(items_a["t-1"], "duplicate", "Lead5254")
        self.store.exclude_item(items_a["t-2"], "broken", "Mona5254")
        self.assertTrue(self.store.unexclude_item(items_a["t-2"], "Lead5254"))
        self.store.exclude_item(items_b["t-1"], "scope", "Dana5254")
        self.store.exclude_item(items_b["t-2"], "scope", "Dana5254")
        self.store.exclude_item(items_a["t-2"], "broken again", "Lead5254")

        status, sheet = self.day.get("/exclusion-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 6", sheet)
        self.assertIn(
            "Median exclusion decisions per actor across batches: 2.00",
            sheet,
        )
        status, raw = self.day.get("/exclusion-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(rows[0][-1], "median_all_exclusion_decisions_per_actor")
        self.assertEqual([row[-1] for row in rows[1:]], ["2.00"] * 6)

        items_c = self.batch("Gamma5254")
        items_d = self.batch("DeltaBatch5254")
        for items in (items_c, items_d):
            self.store.exclude_item(items["t-1"], "duplicate", "Delta5254")
            self.store.exclude_item(items["t-2"], "broken", "Delta5254")

        status, sheet = self.day.get("/exclusion-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 10", sheet)
        self.assertIn(
            "Median exclusion decisions per actor across batches: 2.50",
            sheet,
        )
        status, raw = self.day.get("/exclusion-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual([row[-1] for row in rows[1:]], ["2.50"] * 10)


if __name__ == "__main__":
    unittest.main()
