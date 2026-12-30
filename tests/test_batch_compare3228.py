"""Batch compare: two batches' quality side by side, hand-calculated.

Left "=left-batch": 4 tasks, agree 2/4 = 50.00%, kappa 0.0000
(po=pe=0.5), alpha 0.1250, disagreements adjudicated so final 4,
no-final 0, adjudications 2. Right "right-batch": 2 tasks, agree
2/2 = 100.00%, kappa and alpha undefined (no variation), final 2,
adjudications 0. Differences right-left: tasks -2, agreed 0,
compared -2, agreement +50.00 points, kappa/alpha undefined,
final -2, adjudications -2. Same batch twice and unknown batch
refused by name; nothing preselected on the screen.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from labelward.store_common import StoreError
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class BatchCompareTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        sara, _ = self.store.add_labeler("Sara")
        omar, _ = self.store.add_labeler("Omar")
        self.pair = [sara["id"], omar["id"]]
        self.left = self._batch(
            "=left-batch",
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
            "right-batch",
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

    def test_compare_numbers_and_differences(self) -> None:
        report = self.store.batch_compare(self.left, self.right)
        left, right = report["left"], report["right"]
        self.assertEqual((left["tasks"], left["agreed"], left["compared"]), (4, 2, 4))
        self.assertEqual(str(left["agreement_percent"]), "50.00")
        self.assertEqual(left["kappa"], 0.0)
        self.assertAlmostEqual(left["alpha"], 0.125)
        self.assertEqual(
            (left["final"], left["no_final"], left["adjudications"]), (4, 0, 2)
        )
        self.assertEqual(
            (right["tasks"], right["agreed"], right["compared"]), (2, 2, 2)
        )
        self.assertEqual(str(right["agreement_percent"]), "100.00")
        self.assertIsNone(right["kappa"])
        self.assertIsNone(right["alpha"])
        diff = report["difference"]
        self.assertEqual((diff["tasks"], diff["agreed"], diff["compared"]), (-2, 0, -2))
        self.assertEqual(str(diff["agreement_percent"]), "50.00")
        self.assertIsNone(diff["kappa"])
        self.assertIsNone(diff["alpha"])
        self.assertEqual((diff["final"], diff["adjudications"]), (-2, -2))
        self.assertEqual(str(left["final_percent"]), "100.00")
        self.assertEqual(str(right["final_percent"]), "100.00")
        self.assertEqual(str(diff["final_percent"]), "0.00")

    def test_refusals_and_screen_and_csv(self) -> None:
        with self.assertRaises(StoreError) as caught:
            self.store.batch_compare(self.left, self.left)
        self.assertIn("same batch", str(caught.exception))
        with self.assertRaises(StoreError) as caught:
            self.store.batch_compare(self.left, 999999)
        self.assertIn("not found", str(caught.exception))
        status, page = self.day.get("/batch-compare")
        self.assertEqual(status, 200)
        self.assertIn("choose", page)
        self.assertNotIn(" selected", page)
        status, page = self.day.get(
            f"/batch-compare?left={self.left}&right={self.right}"
        )
        self.assertEqual(status, 200)
        self.assertIn("50.00", page)
        self.assertIn("100.00", page)
        self.assertIn("undefined", page)
        self.assertIn("Final share", page)
        status, raw = self.day.get(
            f"/batch-compare.csv?left={self.left}&right={self.right}"
        )
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        flat = [cell for row in rows for cell in row]
        self.assertIn("'=left-batch", flat)
        self.assertIn("right-batch", flat)
        status, _ = self.day.get(f"/batch-compare?left={self.left}&right={self.left}")
        self.assertEqual(status, 400)
