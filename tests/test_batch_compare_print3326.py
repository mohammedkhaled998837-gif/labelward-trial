"""Printable batch compare sheet, hand-calculated.

Left "=print-left": 4 tasks, agree 2/4 = 50.00%, kappa 0.0000,
alpha 0.1250, final 4 (2 adjudicated), adjudications 2. Right
"print-right": 2 tasks, agree 2/2 = 100.00%, kappa/alpha undefined
(no variation), final 2, adjudications 0. Difference right-left:
tasks -2, agreement +50.00, kappa/alpha undefined, final -2,
adjudications -2. The printed sheet reads the same report as the
screen and CSV: no form, no navigation, no winner, undefined never
0. Same batch twice, unknown batch, and a missing side are refused
by name.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class BatchComparePrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        sara, _ = self.store.add_labeler("Sara")
        omar, _ = self.store.add_labeler("Omar")
        self.pair = [sara["id"], omar["id"]]
        self.left = self._batch(
            "=print-left",
            {
                "t-1": ("positive", "positive"),
                "t-2": ("negative", "negative"),
                "t-3": ("positive", "negative"),
                "t-4": ("negative", "positive"),
            },
        )
        items = {r["external_id"]: r["id"] for r in self.store.list_items(self.left)}
        self.store.adjudicate(
            items["t-3"], [{"label": "positive"}], "lead call", "QA lead"
        )
        self.store.adjudicate(
            items["t-4"], [{"label": "negative"}], "lead call", "QA lead"
        )
        self.right = self._batch(
            "print-right",
            {"u-1": ("positive", "positive"), "u-2": ("positive", "positive")},
        )

    def _batch(self, name: str, answers: dict[str, tuple[str, str]]) -> int:
        rows = "".join(f"{key},text {key}\n" for key in answers)
        result = parse_csv("id,text\n" + rows, LABELS)
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.store.assign_batch(batch_id, self.pair, len(answers))
        items = {r["external_id"]: r["id"] for r in self.store.list_items(batch_id)}
        for external, pair in answers.items():
            for labeler, label in zip(self.pair, pair, strict=True):
                row = self.store.db.execute(
                    "SELECT id FROM assignments WHERE item_id=? AND labeler_id=?",
                    (items[external], labeler),
                ).fetchone()
                self.store.submit(int(row["id"]), [{"label": label}])
        return batch_id

    def test_print_sheet_numbers_and_refusals(self) -> None:
        status, screen = self.day.get(
            f"/batch-compare?left={self.left}&right={self.right}"
        )
        self.assertEqual(status, 200)
        self.assertIn(
            f"/batch-compare/print?left={self.left}&amp;right={self.right}",
            screen,
        )
        status, page = self.day.get(
            f"/batch-compare/print?left={self.left}&right={self.right}"
        )
        self.assertEqual(status, 200)
        for needle in (
            "Batch compare",
            "=print-left",
            "print-right",
            "50.00%",
            "100.00%",
            "0.0000",
            "0.1250",
            "undefined",
            "Final share",
            "Prepared by",
            "Reviewed by",
            "@media print",
        ):
            self.assertIn(needle, page)
        for banned in ("<form", "<select", "<button", "<nav"):
            self.assertNotIn(banned, page)
        # Same numbers as the CSV export of the same comparison.
        status, raw = self.day.get(
            f"/batch-compare.csv?left={self.left}&right={self.right}"
        )
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        flat = [cell for row in rows for cell in row]
        self.assertIn("'=print-left", flat)
        self.assertIn("50.00", flat)
        self.assertIn("100.00", flat)
        self.assertIn("undefined", flat)
        # Refusals by name, nothing printed as a comparison.
        status, page = self.day.get(
            f"/batch-compare/print?left={self.left}&right={self.left}"
        )
        self.assertEqual(status, 400)
        self.assertIn("same batch", page)
        status, page = self.day.get(
            f"/batch-compare/print?left={self.left}&right=999999"
        )
        self.assertEqual(status, 400)
        self.assertIn("not found", page)
        status, page = self.day.get(f"/batch-compare/print?left={self.left}")
        self.assertEqual(status, 400)
        self.assertIn("right", page)
