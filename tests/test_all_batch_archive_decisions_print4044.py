"""Printable all-batch batch-archive decisions register and CSV.

Hand-calculated first: Alpha4044 (its one task excluded, so the
batch is finished) is archived by "=Lead <4044>" why
"=delivered <4044>", restored by Mona4044 why "follow-up <4044>",
then archived again by Karim4044 why "closed <4044>"; Beta4044 is
archived by Dana4044 why "done <4044>". The register is
Decisions 4 = Archived 3 + Restored 1, newest first
Dana4044/Karim4044/Mona4044/Lead, batches
Beta4044/Alpha4044/Alpha4044/Alpha4044, each detail as recorded.
Empty is Decisions 0 named, CSV header only. Markup and CSV
formula cells escaped.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from labelward.store import Store
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]
LEAD = "=Lead <4044>"


def make_finished_batch(store: Store, name: str) -> int:
    result = parse_csv("id,text\nt-1,one\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    item = store.list_items(int(batch_id))[0]
    store.exclude_item(item["id"], "out of scope", "Setup4044")
    return int(batch_id)


class AllBatchArchiveDecisionsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def test_register_across_batches(self) -> None:
        status, sheet = self.day.get("/batch-archive-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable batch-archive decisions", sheet)
        self.assertIn("Decisions 0", sheet)
        self.assertIn("No batch archive decision has been recorded", sheet)
        self.assertNotIn("<form", sheet)
        status, raw = self.day.get("/batch-archive-decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)

        alpha = make_finished_batch(self.store, "Alpha4044")
        beta = make_finished_batch(self.store, "Beta4044")
        self.store.archive_batch(alpha, LEAD, "=delivered <4044>")
        self.store.restore_batch(alpha, "Mona4044", "follow-up <4044>")
        self.store.archive_batch(alpha, "Karim4044", "closed <4044>")
        self.store.archive_batch(beta, "Dana4044", "done <4044>")

        status, sheet = self.day.get("/batch-archive-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 4", sheet)
        self.assertIn("Archived 3", sheet)
        self.assertIn("Restored 1", sheet)
        for text in (
            "Alpha4044",
            "Beta4044",
            "archived finished batch: =delivered &lt;4044&gt;",
            "restored archived batch: follow-up &lt;4044&gt;",
            "archived finished batch: closed &lt;4044&gt;",
            "archived finished batch: done &lt;4044&gt;",
            "=Lead &lt;4044&gt;",
            "Mona4044",
            "Karim4044",
            "Dana4044",
        ):
            self.assertIn(text, sheet)
        self.assertNotIn("=Lead <4044>", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        order = [
            sheet.index(name) for name in ("Dana4044", "Karim4044", "Mona4044", "Lead")
        ]
        self.assertEqual(order, sorted(order))

        status, page = self.day.get(f"/batch/{alpha}/archive")
        self.assertEqual(status, 200)
        self.assertIn("/batch-archive-decisions/print", page)
        self.assertIn("/batch-archive-decisions.csv", page)

        status, raw = self.day.get("/batch-archive-decisions.csv")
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
                "median_decisions_per_batch",
                "median_all_archive_decisions_per_actor",
            ],
        )
        # Alpha4044 has 3 decisions, Beta4044 has 1: sorted 1/3,
        # median (1+3)/2 = 2.00 on every row.
        self.assertEqual([row[5] for row in rows[1:]], ["2.00"] * 4)
        # Four actors with one decision each: median 1.00.
        self.assertEqual([row[6] for row in rows[1:]], ["1.00"] * 4)
        self.assertEqual(len(rows), 5)
        self.assertEqual(
            [row[0] for row in rows[1:]],
            ["Beta4044", "Alpha4044", "Alpha4044", "Alpha4044"],
        )
        self.assertEqual(
            [row[1] for row in rows[1:]],
            ["archived", "archived", "restored", "archived"],
        )
        self.assertEqual(
            [row[3] for row in rows[1:]],
            ["Dana4044", "Karim4044", "Mona4044", "'=Lead <4044>"],
        )


if __name__ == "__main__":
    unittest.main()
