"""Printable gold tasks register across batches and CSV.

Hand-calculated first: Alpha4068 gold G1 text "=gold <4068> one"
expected positive, G2 expected negative; both assigned to
Sara4068, who answers G1 positive (correct) and G2 positive
(wrong): assigned 2, answered 2, correct 1. Beta4068 gold H1
expected negative, assigned to Dana4068, unanswered, then
withdrawn: assigned 1, answered 0, correct 0, named withdrawn.
Gamma4068 has no gold and is absent. Register newest batch
first: Gold tasks 3, Batches 2, Active 2, Withdrawn 1,
Assigned 3, Answered 2, Correct 1, Beta row before the Alpha
rows, CSV header + 3, formula cells escaped. Empty: Gold tasks
0 named, CSV header only. Both read the same store.list_gold
rows the per-batch gold tasks register reads.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from labelward.store import Store
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def make_batch(store: Store, name: str) -> int:
    result = parse_csv("id,text\nt-1,one\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    assert batch_id is not None
    return int(batch_id)


class AllGoldTasks4068Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def test_register_across_batches_and_empty(self) -> None:
        day = self.day
        status, sheet = day.get("/all-gold-tasks/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable gold tasks across batches", sheet)
        self.assertIn("Gold tasks 0", sheet)
        self.assertIn("No gold task has been recorded", sheet)
        status, raw = day.get("/all-gold-tasks.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)

        alpha = make_batch(self.store, "Alpha4068")
        beta = make_batch(self.store, "Beta4068")
        make_batch(self.store, "Gamma4068")
        sara, _ = self.store.add_labeler("Sara4068")
        dana, _ = self.store.add_labeler("Dana4068")
        self.store.add_gold_task(alpha, "G1", "=gold <4068> one", "positive", "QA lead")
        self.store.add_gold_task(alpha, "G2", "two", "negative", "QA lead")
        self.assertEqual(self.store.assign_gold(alpha, [sara["id"]], "QA lead"), 2)
        queue = {
            a["external_id"]: a for a in self.store.assignments_for_labeler(sara["id"])
        }
        for ext in ("G1", "G2"):
            status, _, loc = day.post_form(
                f"/assignment/{queue[ext]['id']}/submit",
                {"label": "positive"},
            )
            self.assertEqual(status, 303, loc)
            self.assertNotIn("err=", loc or "")
        self.store.add_gold_task(beta, "H1", "three", "negative", "QA lead")
        self.assertEqual(self.store.assign_gold(beta, [dana["id"]], "QA lead"), 1)
        item_h1 = self.store.list_gold(beta)[0]["item_id"]
        self.store.set_gold_status(
            beta, item_h1, "withdrawn", "QA lead", "answer disputed"
        )

        status, page = day.get(f"/batch/{alpha}/gold")
        self.assertEqual(status, 200)
        self.assertIn("/all-gold-tasks/print", page)
        self.assertIn("/all-gold-tasks.csv", page)

        status, sheet = day.get("/all-gold-tasks/print")
        self.assertEqual(status, 200)
        self.assertIn("Gold tasks 3", sheet)
        self.assertIn("Batches 2", sheet)
        self.assertIn("Active 2", sheet)
        self.assertIn("Withdrawn 1", sheet)
        self.assertIn("Assigned 3", sheet)
        self.assertIn("Answered 2", sheet)
        self.assertIn("Correct 1", sheet)
        self.assertIn("Beta4068", sheet)
        self.assertIn("Alpha4068", sheet)
        self.assertNotIn("Gamma4068", sheet)
        self.assertIn("=gold &lt;4068&gt; one", sheet)
        self.assertIn("withdrawn", sheet)
        self.assertLess(sheet.index("Beta4068"), sheet.index("Alpha4068"))
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by / date", sheet)
        self.assertIn("Reviewed by / date", sheet)

        status, raw = day.get("/all-gold-tasks.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            [
                "batch",
                "task",
                "text",
                "expected",
                "status",
                "assigned",
                "answered",
                "correct",
                "median_gold_tasks_per_batch",
                "median_all_answered_per_gold_task",
            ],
        )
        self.assertEqual(len(rows), 1 + 3)
        self.assertEqual(
            [r[0] for r in rows[1:]],
            ["Beta4068", "Alpha4068", "Alpha4068"],
        )
        self.assertEqual([r[1] for r in rows[1:]], ["H1", "G1", "G2"])
        self.assertEqual(rows[1][4:], ["withdrawn", "1", "0", "0", "1.50", "1.00"])
        self.assertEqual(
            rows[2][3:], ["positive", "active", "1", "1", "1", "1.50", "1.00"]
        )
        self.assertEqual(
            rows[3][3:], ["negative", "active", "1", "1", "0", "1.50", "1.00"]
        )
        flat = [cell for row in rows for cell in row]
        self.assertIn("'=gold <4068> one", flat)


if __name__ == "__main__":
    unittest.main()
