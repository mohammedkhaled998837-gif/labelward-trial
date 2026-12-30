"""Printable all-batch review verdict decisions register and CSV.

Hand-calculated first: batch Alpha4013, 4 tasks both labelers
submit positive, sample of 4 drawn; verdict correct by
"=Lead <4013>" on the first sampled task, verdict error by
Mona4013 on the second, then Karim4013 clears Mona4013's verdict.
Batch Beta4013 likewise, verdict correct by Dana4013. The
register is Decisions 4 = recorded 3 + cleared 1, newest first
Dana/Karim/Mona/Lead, each row naming the batch as recorded now,
the recorded detail, and who decided. Empty is Decisions 0 named,
CSV header only. Markup is escaped and CSV formula cells are
escaped.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class AllReviewVerdictDecisionsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def batch_sample(self, name: str) -> tuple[int, int, list[int]]:
        result = parse_csv("id,text\nt-1,one\nt-2,two\nt-3,three\nt-4,four\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        sara, _ = self.store.add_labeler(f"Sara-{name}")
        omar, _ = self.store.add_labeler(f"Omar-{name}")
        self.store.assign_batch(batch_id, [sara["id"], omar["id"]], 4)
        for labeler in (sara, omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                self.store.submit(assignment["id"], [{"label": "positive"}])
        sample = self.store.draw_review_sample(batch_id, "4", "4013", "95", "Lead")
        detail = self.store.get_review_sample(sample["id"])
        assert detail is not None
        item_ids = [item["item_id"] for item in detail["items"]]
        self.assertEqual(len(item_ids), 4)
        return batch_id, sample["id"], item_ids

    def test_register_across_batches(self) -> None:
        status, sheet = self.day.get("/review-verdict-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable review verdict decisions", sheet)
        self.assertIn("Decisions 0", sheet)
        self.assertIn("No review verdict decision has been recorded", sheet)
        self.assertNotIn("<form", sheet)
        status, raw = self.day.get("/review-verdict-decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)

        batch_a, sample_a, items_a = self.batch_sample("Alpha4013")
        batch_b, sample_b, items_b = self.batch_sample("Beta4013")
        self.store.record_review_verdict(
            batch_a, sample_a, items_a[0], "correct", "=Lead <4013>", ""
        )
        self.store.record_review_verdict(
            batch_a, sample_a, items_a[1], "error", "Mona4013", ""
        )
        self.store.clear_review_verdict(batch_a, sample_a, items_a[1], "Karim4013")
        self.store.record_review_verdict(
            batch_b, sample_b, items_b[0], "correct", "Dana4013", ""
        )

        status, sheet = self.day.get("/review-verdict-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 4", sheet)
        self.assertIn("Recorded 3", sheet)
        self.assertIn("Cleared 1", sheet)
        self.assertIn("Alpha4013", sheet)
        self.assertIn("Beta4013", sheet)
        self.assertIn("=Lead &lt;4013&gt;", sheet)
        self.assertNotIn("=Lead <4013>", sheet)
        self.assertNotIn("<form", sheet)
        self.assertNotIn("<input", sheet)
        self.assertNotIn("<button", sheet)
        order = [
            sheet.index(name) for name in ("Dana4013", "Karim4013", "Mona4013", "Lead")
        ]
        self.assertEqual(order, sorted(order))

        status, page = self.day.get(f"/batch/{batch_a}")
        self.assertEqual(status, 200)
        self.assertIn("/review-verdict-decisions/print", page)
        self.assertIn("/review-verdict-decisions.csv", page)

        status, raw = self.day.get("/review-verdict-decisions.csv")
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
                "median_review_verdict_decisions_per_batch",
                "median_all_review_verdict_decisions_per_actor",
            ],
        )
        self.assertEqual(len(rows), 5)
        self.assertEqual([row[5] for row in rows[1:]], ["2.00"] * 4)
        self.assertEqual([row[6] for row in rows[1:]], ["1.00"] * 4)
        self.assertEqual(
            [row[0] for row in rows[1:]],
            ["recorded", "cleared", "recorded", "recorded"],
        )
        self.assertEqual(
            [row[3] for row in rows[1:]],
            ["Dana4013", "Karim4013", "Mona4013", "'=Lead <4013>"],
        )
        self.assertEqual(rows[1][1], "Beta4013")
        self.assertEqual(rows[4][2], f"sample {sample_a}: correct")


if __name__ == "__main__":
    unittest.main()
