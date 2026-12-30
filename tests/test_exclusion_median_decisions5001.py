"""Median exclusion decisions per batch beside the register.

Hand-calculated first: Alpha5001 records 3 exclusion decisions
(exclude t-1, exclude t-2, un-exclude t-1), Beta5001 records 1
(exclude t-1), Gamma5001 records 2 (exclude t-1, exclude t-2),
and a quiet batch records none and stays outside. Counts sorted
1/2/3, so the median is 2.00 beside Decisions 6 on the printable
register and every CSV row. Adding Delta5001 with 4 decisions
(exclude t-1, t-2, t-3, un-exclude t-1) makes counts 1/2/3/4,
median (2+3)/2 = 2.50. An empty register is undefined, never 0,
and its CSV is the header only, new column last.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.importers import parse_csv
from labelward.pages.all_exclusion_decisions_print import (
    median_exclusion_decisions_per_batch,
)
from labelward.store import Store
from labelward.store_work_manage import ExclusionDecisionRow4008
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def make_batch(store: Store, name: str) -> int:
    result = parse_csv("id,text\nt-1,one\nt-2,two\nt-3,three\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    assert batch_id is not None
    return int(batch_id)


def items_by_id(store: Store, batch_id: int) -> dict[str, int]:
    items: dict[str, int] = {}
    for item in store.list_items(batch_id):
        item_id = item["id"]
        assert item_id is not None
        items[item["external_id"]] = item_id
    return items


class ExclusionMedianDecisions5001Test(unittest.TestCase):
    def test_median_unit_counts(self) -> None:
        def entries(counts: dict[str, int]) -> list[ExclusionDecisionRow4008]:
            return [
                {
                    "kind": "task_excluded",
                    "batch_name": name,
                    "detail": "",
                    "actor": "",
                    "created_at": "",
                }
                for name, count in counts.items()
                for _ in range(count)
            ]

        self.assertEqual(
            median_exclusion_decisions_per_batch(
                entries({"Alpha5001": 3, "Beta5001": 1, "Gamma5001": 2})
            ),
            Fraction(2),
        )
        self.assertEqual(
            median_exclusion_decisions_per_batch(
                entries({"Alpha5001": 1, "Beta5001": 4})
            ),
            Fraction(5, 2),
        )
        self.assertIsNone(median_exclusion_decisions_per_batch([]))

    def test_median_beside_register_counts_print_and_csv(self) -> None:
        day = HttpDay()
        try:
            store = day.store
            alpha = make_batch(store, "Alpha5001")
            beta = make_batch(store, "Beta5001")
            gamma = make_batch(store, "Gamma5001")
            make_batch(store, "Quiet5001")
            alpha_items = items_by_id(store, alpha)
            store.exclude_item(alpha_items["t-1"], "duplicate", "Lead5001")
            store.exclude_item(alpha_items["t-2"], "broken source", "Mona5001")
            self.assertTrue(store.unexclude_item(alpha_items["t-1"], "Karim5001"))
            beta_items = items_by_id(store, beta)
            store.exclude_item(beta_items["t-1"], "out of scope", "Dana5001")
            gamma_items = items_by_id(store, gamma)
            store.exclude_item(gamma_items["t-1"], "duplicate", "Lead5001")
            store.exclude_item(gamma_items["t-2"], "broken source", "Mona5001")

            status, sheet = day.get("/exclusion-decisions/print")
            self.assertEqual(status, 200)
            self.assertIn("Decisions 6", sheet)
            self.assertIn("Median exclusion decisions per batch: 2.00", sheet)

            status, raw = day.get("/exclusion-decisions.csv")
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
                    "median_exclusion_decisions_per_batch",
                    "median_all_exclusion_decisions_per_actor",
                ],
            )
            self.assertEqual(len(rows), 1 + 6)
            self.assertEqual([r[5] for r in rows[1:]], ["2.00"] * 6)
            self.assertEqual([r[6] for r in rows[1:]], ["1.50"] * 6)

            delta = make_batch(store, "Delta5001")
            delta_items = items_by_id(store, delta)
            store.exclude_item(delta_items["t-1"], "duplicate", "Lead5001")
            store.exclude_item(delta_items["t-2"], "broken source", "Mona5001")
            store.exclude_item(delta_items["t-3"], "out of scope", "Dana5001")
            self.assertTrue(store.unexclude_item(delta_items["t-1"], "Karim5001"))

            status, sheet = day.get("/exclusion-decisions/print")
            self.assertEqual(status, 200)
            self.assertIn("Decisions 10", sheet)
            self.assertIn("Median exclusion decisions per batch: 2.50", sheet)
            status, raw = day.get("/exclusion-decisions.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(len(rows), 1 + 10)
            self.assertEqual([r[5] for r in rows[1:]], ["2.50"] * 10)
            self.assertEqual([r[6] for r in rows[1:]], ["2.50"] * 10)
        finally:
            day.close()

    def test_empty_register_undefined_header_only(self) -> None:
        empty = HttpDay()
        try:
            status, sheet = empty.get("/exclusion-decisions/print")
            self.assertEqual(status, 200)
            self.assertIn("Decisions 0", sheet)
            self.assertIn("Median exclusion decisions per batch: undefined", sheet)
            status, raw = empty.get("/exclusion-decisions.csv")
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
                        "median_exclusion_decisions_per_batch",
                        "median_all_exclusion_decisions_per_actor",
                    ]
                ],
            )
        finally:
            empty.close()


if __name__ == "__main__":
    unittest.main()
