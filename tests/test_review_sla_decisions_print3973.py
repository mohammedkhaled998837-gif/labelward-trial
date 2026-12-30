"""Printable review turnaround decisions register and CSV.

Hand-calculated first: batch A target 3 days decided by
"=Lead <3973>", packet PK-1 pending. Correcting the target to
5 days by Mona3973 (reason "=client <3973> extended"),
withdrawing the packet by Karim3973, restoring it by Dana3973,
and withdrawing batch B's target by Lina3973 gives Decisions 4
= Corrected 1 + Withdrawn 2 + Restored 1, newest first. The
turnaround sheet prints current targets and packets only, so
who corrected, withdrew or restored one and why lives only
here. An empty register names Decisions 0, CSV header only.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class ReviewSlaDecisionsPrint3973Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\np-1,one\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "sla-decisions-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        result_b = parse_csv("id,text\nq-1,one\n", LABELS)
        batch_b, _ = self.store.create_batch_from_import(
            "sla-decisions-batch-b", "classification", LABELS, "csv", result_b
        )
        assert isinstance(batch_b, int)
        self.batch_b = batch_b

    def tearDown(self) -> None:
        self.day.close()

    def test_register_matches_hand_calc(self) -> None:
        day, store = self.day, self.store
        batch_id, batch_b = self.batch_id, self.batch_b

        status, sheet = day.get("/review-sla/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable review turnaround decisions", sheet)
        self.assertIn("Decisions 0", sheet)
        self.assertIn("No review turnaround decision has been recorded", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        status, raw = day.get("/review-sla/decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)

        status, page = day.get(f"/batch/{batch_id}/review-sla")
        self.assertEqual(status, 200)
        self.assertIn("/review-sla/decisions/print", page)

        target_id = store.add_review_sla_target(
            batch_id,
            "3",
            "client contract",
            "=Lead <3973>",
            "2027-02-01",
            "=Lead <3973>",
        )
        entry_id = store.add_review_sla_entry(
            batch_id, "PK-1", "2027-02-02", "pending", "Sara3973", "Sara3973"
        )
        store.correct_review_sla_target(
            batch_id,
            target_id,
            "5",
            "client contract",
            "=Lead <3973>",
            "2027-02-01",
            "=client <3973> extended",
            "Mona3973",
        )
        store.withdraw_review_sla_entry(batch_id, entry_id, "wrong packet", "Karim3973")
        store.restore_review_sla_entry(
            batch_id, entry_id, "packet confirmed", "Dana3973"
        )
        target_b = store.add_review_sla_target(
            batch_b,
            "2",
            "internal plan",
            "Omar3973",
            "2027-02-01",
            "Omar3973",
        )
        store.withdraw_review_sla_target(batch_b, target_b, "plan dropped", "Lina3973")

        status, sheet = day.get("/review-sla/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 4", sheet)
        # Batch A has 3 decisions and batch B 1: median 2.00.
        self.assertIn("Median review turnaround decisions per batch: 2.00", sheet)
        self.assertIn("Corrected 1", sheet)
        self.assertIn("Withdrawn 2", sheet)
        self.assertIn("Restored 1", sheet)
        self.assertIn("3 days / 2027-02-01", sheet)
        self.assertIn("5 days / 2027-02-01", sheet)
        self.assertIn("PK-1", sheet)
        self.assertIn("=client &lt;3973&gt; extended", sheet)
        self.assertNotIn("=client <3973>", sheet)
        order = [
            sheet.index(name)
            for name in ("Lina3973", "Dana3973", "Karim3973", "Mona3973")
        ]
        self.assertEqual(order, sorted(order))

        status, raw = day.get("/review-sla/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 5)
        self.assertEqual(rows[0][0], "action")
        self.assertEqual(
            [r[0] for r in rows[1:]],
            ["withdrawn", "restored", "withdrawn", "corrected"],
        )
        self.assertIn("'=client <3973> extended", raw)
        self.assertEqual(rows[0][-2], "median_review_sla_decisions_per_batch")
        self.assertEqual([row[-2] for row in rows[1:]], ["2.00"] * 4)
        # Mona, Karim, Dana and Lina each recorded one: median 1.00.
        self.assertEqual(rows[0][-1], "median_all_review_sla_decisions_per_actor")
        self.assertEqual([row[-1] for row in rows[1:]], ["1.00"] * 4)


if __name__ == "__main__":
    unittest.main()
