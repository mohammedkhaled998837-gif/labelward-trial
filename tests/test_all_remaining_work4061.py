"""Printable remaining-work register across batches (sheet 4061).

Hand-calculated first: Alpha4061 has 6 tasks assigned with no
overlap to "=Lead <4061>" (3) and Omar4061 (3). Lead submits 2
and 1 of those is sent back, so Lead pending 1 + rework 1 =
remaining 2; Omar pending 3 = remaining 3; Alpha remaining 5,
unassigned 0, open disagreements 0. Beta4061 has 4 tasks and no
assignments: remaining 0, unassigned 4. Register totals:
Batches 2, Remaining 5 = Pending 4 + Rework 1, Unassigned 4,
Open disagreements 0. CSV header + 3 rows (the two Alpha labeler
rows and one Beta zero row). Empty (no batches) is named and its
CSV is header only. Both read the same capacity_remaining counts
the per-batch Completion forecast screen reads; no rate assumed.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral"]


class AllRemainingWork4061Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def _batch(self, name: str, count: int) -> int:
        lines = ["id,text"] + [f"t-{n},task {n}" for n in range(1, count + 1)]
        result = parse_csv("\n".join(lines) + "\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        return batch_id

    def test_register_totals_and_empty(self) -> None:
        day = self.day
        status, sheet = day.get("/remaining-work/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable remaining work across batches", sheet)
        self.assertIn("Batches 0", sheet)
        self.assertIn("No batch has been recorded", sheet)
        status, raw = day.get("/remaining-work.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)

        alpha = self._batch("Alpha4061", 6)
        self._batch("Beta4061", 4)
        lead, _ = self.store.add_labeler("=Lead <4061>")
        omar, _ = self.store.add_labeler("Omar4061")
        self.store.assign_batch(alpha, [lead["id"], omar["id"]], 0)
        lead_pending = [
            a
            for a in self.store.assignments_for_labeler(lead["id"])
            if a["status"] == "pending"
        ]
        self.assertEqual(len(lead_pending), 3)
        for assignment in lead_pending[:2]:
            self.store.submit(assignment["id"], [{"label": "positive"}])
        self.store.request_rework(lead_pending[0]["id"], "fix the label", "Omar4061")

        status, page = day.get(f"/batch/{alpha}/capacity")
        self.assertEqual(status, 200)
        self.assertIn("/remaining-work/print", page)
        self.assertIn("/remaining-work.csv", page)

        status, sheet = day.get("/remaining-work/print")
        self.assertEqual(status, 200)
        self.assertIn(
            "Batches 2 · Remaining 5 = Pending 4 + Rework 1 · "
            "Unassigned 4 · Open disagreements 0",
            sheet,
        )
        self.assertIn("Median remaining per batch: 2.50", sheet)
        self.assertIn("Median remaining across batches per labeler: 2.50", sheet)
        self.assertIn("Alpha4061", sheet)
        self.assertIn("Beta4061", sheet)
        self.assertIn("=Lead &lt;4061&gt;", sheet)
        self.assertIn("Omar4061", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)

        status, raw = day.get("/remaining-work.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            [
                "batch",
                "labeler",
                "pending",
                "rework",
                "remaining",
                "batch_remaining",
                "unassigned",
                "open_disagreements",
                "median_remaining_per_batch",
                "median_all_remaining_per_labeler",
            ],
        )
        self.assertEqual(len(rows), 1 + 3)
        by_labeler = {r[1]: r for r in rows[1:]}
        self.assertEqual(
            by_labeler["'=Lead <4061>"],
            [
                "Alpha4061",
                "'=Lead <4061>",
                "1",
                "1",
                "2",
                "5",
                "0",
                "0",
                "2.50",
                "2.50",
            ],
        )
        self.assertEqual(
            by_labeler["Omar4061"],
            [
                "Alpha4061",
                "Omar4061",
                "3",
                "0",
                "3",
                "5",
                "0",
                "0",
                "2.50",
                "2.50",
            ],
        )
        self.assertEqual(
            by_labeler[""],
            ["Beta4061", "", "0", "0", "0", "0", "4", "0", "2.50", "2.50"],
        )


if __name__ == "__main__":
    unittest.main()
