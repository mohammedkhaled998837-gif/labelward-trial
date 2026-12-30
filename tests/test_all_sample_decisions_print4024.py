"""Printable all-batch review-sample decisions register and CSV.

Hand-calculated first: Alpha4024 has 4 tasks, Sara4024 and
Omar4024 both label all 4 positive, so population 4 finals. Draw
size 2 seed 4024 confidence 95 by "=Lead <4024>", cancel by
Mona4024 with reason "superseded <4024>", restore by Karim4024.
Beta4024 likewise population 4, draw size 3 seed 4025 confidence
90 by Dana4024. The register is Decisions 4 = Drawn 2 +
Cancelled 1 + Restored 1, newest first Dana4024, Karim4024,
Mona4024, =Lead <4024>, each row naming the batch as recorded
now, the decision, the recorded detail, and who decided. Hand
median per batch: Alpha4024 has 3 decisions (drawn, cancelled,
restored) and Beta4024 has 1 (drawn), so sorted counts 1, 3 and
the median is (1 + 3) / 2 = 2.00. Hand median per actor:
Dana4024, Karim4024, Mona4024 and =Lead <4024> recorded 1
decision each, so sorted counts 1, 1, 1, 1 and the median is
(1 + 1) / 2 = 1.00. Empty
is Decisions 0 named, CSV header only. Markup is escaped and CSV
formula cells are escaped.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class AllSampleDecisionsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def batch(self, name: str, first: str, second: str) -> int:
        result = parse_csv("id,text\nt-1,one\nt-2,two\nt-3,three\nt-4,four\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        labelers = [self.store.add_labeler(n)[0] for n in (first, second)]
        outcome = self.store.assign_batch(batch_id, [x["id"] for x in labelers], 4)
        self.assertEqual(outcome["created"], 8)
        for labeler in labelers:
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                if assignment["batch_id"] == batch_id:
                    self.store.submit(
                        assignment["id"],
                        [{"label": "positive", "bbox": None, "coord": None}],
                    )
        return batch_id

    def test_register_across_batches(self) -> None:
        status, sheet = self.day.get("/sample-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable review-sample decisions", sheet)
        self.assertIn("Decisions 0 = Drawn 0 + Cancelled 0 + Restored 0", sheet)
        self.assertIn("No review-sample decision has been recorded", sheet)
        self.assertNotIn("<form", sheet)
        status, raw = self.day.get("/sample-decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)

        alpha = self.batch("Alpha4024", "Sara4024", "Omar4024")
        sample_a = int(
            self.store.draw_review_sample(alpha, "2", "4024", "95", "=Lead <4024>")[
                "id"
            ]
        )
        self.store.set_review_sample_status(
            alpha, sample_a, "cancelled", "Mona4024", "superseded <4024>"
        )
        self.store.set_review_sample_status(alpha, sample_a, "active", "Karim4024", "")
        beta = self.batch("Beta4024", "Lina4024", "Hossam4024")
        sample_b = int(
            self.store.draw_review_sample(beta, "3", "4025", "90", "Dana4024")["id"]
        )

        status, sheet = self.day.get("/sample-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 4 = Drawn 2 + Cancelled 1 + Restored 1", sheet)
        # Hand median per batch: counts 3 (Alpha4024) and 1
        # (Beta4024), sorted 1, 3, median (1 + 3) / 2 = 2.00.
        self.assertIn("Median review-sample decisions per batch: 2.00", sheet)
        # Hand median per actor: four actors with 1 decision
        # each, sorted 1, 1, 1, 1, median (1 + 1) / 2 = 1.00.
        self.assertIn(
            "Median review-sample decisions per actor across batches: 1.00",
            sheet,
        )
        self.assertIn("Alpha4024", sheet)
        self.assertIn("Beta4024", sheet)
        self.assertIn(
            f"sample {sample_b}: size 3 seed 4025 confidence 90 population 4", sheet
        )
        self.assertIn(f"sample {sample_a}: superseded &lt;4024&gt;", sheet)
        self.assertIn(
            f"sample {sample_a}: size 2 seed 4024 confidence 95 population 4", sheet
        )
        self.assertIn("=Lead &lt;4024&gt;", sheet)
        self.assertNotIn("=Lead <4024>", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        order = [
            sheet.index(name) for name in ("Dana4024", "Karim4024", "Mona4024", "Lead")
        ]
        self.assertEqual(order, sorted(order))

        status, page = self.day.get(f"/batch/{alpha}/review-sample")
        self.assertEqual(status, 200)
        self.assertIn("/sample-decisions/print", page)
        self.assertIn("/sample-decisions.csv", page)

        status, raw = self.day.get("/sample-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            [
                "batch",
                "decision",
                "detail",
                "by",
                "when",
                "median_sample_decisions_per_batch",
                "median_all_sample_decisions_per_actor",
            ],
        )
        self.assertEqual(len(rows), 5)
        # Hand medians above: per batch (1 + 3) / 2 = 2.00,
        # per actor (1 + 1) / 2 = 1.00, on every row.
        self.assertEqual([row[5] for row in rows[1:]], ["2.00"] * 4)
        self.assertEqual([row[6] for row in rows[1:]], ["1.00"] * 4)
        self.assertEqual(
            [row[0] for row in rows[1:]],
            ["Beta4024", "Alpha4024", "Alpha4024", "Alpha4024"],
        )
        self.assertEqual(
            [row[1] for row in rows[1:]],
            ["drawn", "restored", "cancelled", "drawn"],
        )
        self.assertEqual(
            [row[3] for row in rows[1:]],
            ["Dana4024", "Karim4024", "Mona4024", "'=Lead <4024>"],
        )
        self.assertEqual(rows[3][2], f"sample {sample_a}: superseded <4024>")


if __name__ == "__main__":
    unittest.main()
