"""Median adjudication decisions per batch beside the register.

Hand-calculated first: Alpha4976 t-1 adjudicated, t-2
adjudicated then undone (3 decisions); Beta4976 t-1 adjudicated
(1); Gamma4976 t-1 and t-2 adjudicated (2); a quiet batch with
no decision stays out. Counts 3/1/2 sorted 1/2/3, median 2.00
beside Decisions 6 on the batch screen, the printable register,
and every CSV row. Adding Delta4976 with 4 decisions (t-1, t-2
adjudicated, both undone) makes counts 1/2/3/4, median 2.50.
Empty register: undefined, CSV header only. Every decision is
by Lead4976 alone, so the per-actor median is the single count:
6.00, then 10.00 after Delta4976.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.importers import parse_csv
from labelward.pages.all_adjudication_decisions_print import (
    median_adjudication_decisions_per_batch,
    median_adjudication_decisions_per_batch_text,
)
from labelward.store_work_manage import AdjudicationDecisionRow3994
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class AdjudicationMedianDecisionsTest(unittest.TestCase):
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
        items = {
            row["external_id"]: row["id"] for row in self.store.list_items(batch_id)
        }
        return batch_id, items

    def adjudicate(self, item_id: int, label: str = "positive") -> None:
        self.store.adjudicate(
            item_id,
            [{"label": label, "bbox": None, "coord": None}],
            "checked by hand",
            "Lead4976",
        )

    def test_median_edges(self) -> None:
        self.assertIsNone(median_adjudication_decisions_per_batch([]))
        self.assertEqual(median_adjudication_decisions_per_batch_text([]), "undefined")
        entries: list[AdjudicationDecisionRow3994] = [
            {"batch_name": name} for name in ("A", "A", "B")
        ]
        self.assertEqual(
            median_adjudication_decisions_per_batch(entries), Fraction(3, 2)
        )

    def test_median_beside_register_screen_print_csv(self) -> None:
        status, sheet = self.day.get("/adjudication-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Median adjudication decisions per batch: undefined", sheet)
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

        alpha, items_a = self.batch("Alpha4976")
        _, items_b = self.batch("Beta4976")
        _, items_g = self.batch("Gamma4976")
        self.batch("Quiet4976")
        self.adjudicate(items_a["t-1"])
        self.adjudicate(items_a["t-2"], "negative")
        self.assertTrue(self.store.undo_adjudication(items_a["t-2"], "Lead4976"))
        self.adjudicate(items_b["t-1"])
        self.adjudicate(items_g["t-1"])
        self.adjudicate(items_g["t-2"], "negative")

        status, page = self.day.get(f"/batch/{alpha}")
        self.assertEqual(status, 200)
        self.assertIn("Median adjudication decisions per batch: 2.00", page)

        status, sheet = self.day.get("/adjudication-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 6", sheet)
        self.assertIn("Median adjudication decisions per batch: 2.00", sheet)
        self.assertIn(
            "Median adjudication decisions per actor across batches: 6.00",
            sheet,
        )

        status, raw = self.day.get("/adjudication-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 7)
        self.assertEqual(
            rows[0][-2:],
            [
                "median_adjudication_decisions_per_batch",
                "median_all_adjudication_decisions_per_actor",
            ],
        )
        self.assertEqual([row[-2] for row in rows[1:]], ["2.00"] * 6)
        self.assertEqual([row[-1] for row in rows[1:]], ["6.00"] * 6)

        _, items_d = self.batch("Delta4976")
        self.adjudicate(items_d["t-1"])
        self.adjudicate(items_d["t-2"], "negative")
        self.assertTrue(self.store.undo_adjudication(items_d["t-1"], "Lead4976"))
        self.assertTrue(self.store.undo_adjudication(items_d["t-2"], "Lead4976"))

        status, sheet = self.day.get("/adjudication-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Median adjudication decisions per batch: 2.50", sheet)
        self.assertIn(
            "Median adjudication decisions per actor across batches: 10.00",
            sheet,
        )
        status, raw = self.day.get("/adjudication-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual([row[-2] for row in rows[1:]], ["2.50"] * 10)
        self.assertEqual([row[-1] for row in rows[1:]], ["10.00"] * 10)
