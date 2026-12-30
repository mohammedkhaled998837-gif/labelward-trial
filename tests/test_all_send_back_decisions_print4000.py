"""Printable all-batch send-back decisions register and CSV.

Hand-calculated first: batch Alpha4000 t-1 sent back by
"=Lead <4000>" with note "=boundary <4000> wrong", t-2 sent back
by Mona4000 then recalled by Karim4000; batch Beta4000 t-1 sent
back by Dana4000. The register is Decisions 4 = sent back 3 +
recalled 1, newest first Dana/Karim/Mona/Lead, each row naming
the batch as recorded now, the recorded detail, and who decided.
Empty is Decisions 0 named, CSV header only. Markup is escaped
and CSV formula cells are escaped.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class AllSendBackDecisionsPrintTest(unittest.TestCase):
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
        sara, _ = self.store.add_labeler(f"Sara-{name}")
        omar, _ = self.store.add_labeler(f"Omar-{name}")
        self.store.assign_batch(batch_id, [sara["id"], omar["id"]], 0)
        items = {
            row["external_id"]: row["id"] for row in self.store.list_items(batch_id)
        }
        assignments: dict[str, int] = {}
        for external in ("t-1", "t-2"):
            assignment = self.store.db.execute(
                "SELECT id FROM assignments WHERE item_id = ?",
                (items[external],),
            ).fetchone()
            assignments[external] = int(assignment["id"])
            self.store.submit(assignments[external], [{"label": "positive"}])
        return batch_id, assignments

    def test_register_across_batches(self) -> None:
        status, sheet = self.day.get("/send-back-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable send-back decisions", sheet)
        self.assertIn("Decisions 0", sheet)
        self.assertIn("No send-back decision has been recorded", sheet)
        self.assertNotIn("<form", sheet)
        status, raw = self.day.get("/send-back-decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)

        batch_a, assignments_a = self.batch("Alpha4000")
        _, assignments_b = self.batch("Beta4000")
        self.store.request_rework(
            assignments_a["t-1"], "=boundary <4000> wrong", "=Lead <4000>"
        )
        self.store.request_rework(
            assignments_a["t-2"], "label does not fit", "Mona4000"
        )
        self.assertTrue(self.store.recall_rework(assignments_a["t-2"], "Karim4000"))
        self.store.request_rework(assignments_b["t-1"], "checked by hand", "Dana4000")

        status, sheet = self.day.get("/send-back-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 4", sheet)
        self.assertIn("Sent back 3", sheet)
        self.assertIn("Recalled 1", sheet)
        self.assertIn("Alpha4000", sheet)
        self.assertIn("Beta4000", sheet)
        self.assertIn("=Lead &lt;4000&gt;", sheet)
        self.assertIn("=boundary &lt;4000&gt; wrong", sheet)
        self.assertNotIn("=Lead <4000>", sheet)
        self.assertNotIn("<form", sheet)
        self.assertNotIn("<input", sheet)
        self.assertNotIn("<button", sheet)
        order = [
            sheet.index(name) for name in ("Dana4000", "Karim4000", "Mona4000", "Lead")
        ]
        self.assertEqual(order, sorted(order))

        status, page = self.day.get(f"/batch/{batch_a}")
        self.assertEqual(status, 200)
        self.assertIn("/send-back-decisions/print", page)
        self.assertIn("/send-back-decisions.csv", page)

        status, raw = self.day.get("/send-back-decisions.csv")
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
                "median_send_back_decisions_per_batch",
                "median_all_send_back_decisions_per_actor",
            ],
        )
        self.assertEqual(len(rows), 5)
        self.assertEqual([row[5] for row in rows[1:]], ["2.00"] * 4)
        self.assertEqual([row[6] for row in rows[1:]], ["1.00"] * 4)
        self.assertEqual(
            [row[0] for row in rows[1:]],
            ["sent_back", "recalled", "sent_back", "sent_back"],
        )
        self.assertEqual(
            [row[3] for row in rows[1:]],
            ["Dana4000", "Karim4000", "Mona4000", "'=Lead <4000>"],
        )
        self.assertEqual(
            rows[4][2],
            "task t-1 back to Sara-Alpha4000 \u2014 =boundary <4000> wrong",
        )


if __name__ == "__main__":
    unittest.main()
