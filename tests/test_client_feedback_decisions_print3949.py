"""Printable client feedback decisions register and CSV.

Hand-calculated first: batch A item "=CF <3949>" blocking open is
corrected by "=Lead <3949>" to major addressed; item CF-B is
withdrawn by Mona3949 and restored by Omar3949; batch B item CF-C
is withdrawn by Dana3949. The register is Decisions 4 = corrected 1
+ withdrawn 2 + restored 1, newest first, each row naming the batch,
the item reference as recorded now, the old and new values, the
reason, and who decided. Empty is Decisions 0 named, CSV header
only. Markup is escaped and CSV formula cells are escaped.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class ClientFeedbackDecisionsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def batch(self, name: str) -> int:
        result = parse_csv("id,text\nt-1,one\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        return batch_id

    def test_register_counts_newest_first_and_csv(self) -> None:
        store, day = self.store, self.day
        status, sheet = day.get("/client-feedback/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable client feedback decisions", sheet)
        self.assertIn("Decisions 0", sheet)
        self.assertIn("No client feedback decision has been recorded", sheet)
        self.assertNotIn("<form", sheet)
        status, raw = day.get("/client-feedback/decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)

        batch_a = self.batch("feedback-a3949")
        first = store.add_client_feedback(
            batch_a,
            "=CF <3949>",
            "2027-01-15",
            "two labels wrong",
            "blocking",
            "open",
            "QA lead",
        )
        second = store.add_client_feedback(
            batch_a,
            "CF-B",
            "2027-01-15",
            "report unclear",
            "major",
            "open",
            "QA lead",
        )
        store.correct_client_feedback(
            batch_a,
            first,
            "=CF <3949>",
            "2027-01-15",
            "two labels wrong",
            "major",
            "addressed",
            "client confirmed",
            "=Lead <3949>",
            addressed_date="2027-01-16",
            addressed_by="Sara3949",
            response="fixed and resent",
        )
        store.withdraw_client_feedback(batch_a, second, "sent in error", "Mona3949")
        store.restore_client_feedback(batch_a, second, "client resent it", "Omar3949")
        batch_b = self.batch("feedback-b3949")
        third = store.add_client_feedback(
            batch_b,
            "CF-C",
            "2027-01-17",
            "duplicate note",
            "minor",
            "open",
            "QA lead",
        )
        store.withdraw_client_feedback(batch_b, third, "duplicate", "Dana3949")

        status, page = day.get(f"/batch/{batch_a}/client-feedback")
        self.assertEqual(status, 200)
        self.assertIn("/client-feedback/decisions/print", page)
        self.assertIn("/client-feedback/decisions.csv", page)

        status, sheet = day.get("/client-feedback/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 4", sheet)
        self.assertIn("Corrected 1", sheet)
        self.assertIn("Withdrawn 2", sheet)
        self.assertIn("Restored 1", sheet)
        self.assertIn("feedback-a3949", sheet)
        self.assertIn("feedback-b3949", sheet)
        self.assertIn("=CF &lt;3949&gt;", sheet)
        self.assertNotIn("=CF <3949>", sheet)
        self.assertIn("client confirmed", sheet)
        # Newest first: Dana3949 (last) before =Lead (first).
        self.assertLess(sheet.index("Dana3949"), sheet.index("Omar3949"))
        self.assertLess(sheet.index("Omar3949"), sheet.index("Mona3949"))
        self.assertNotIn("<form", sheet)
        self.assertNotIn("<input", sheet)

        status, raw = day.get("/client-feedback/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 5)
        self.assertEqual(rows[0][0], "action")
        self.assertEqual(rows[1][0], "withdrawn")
        self.assertIn("Dana3949", rows[1])
        flat = [cell for row in rows for cell in row]
        self.assertIn("'=Lead <3949>", flat)
        self.assertIn("'=CF <3949>", flat)
        # Batch A 3 decisions, batch B 1: median 2.00 by hand.
        self.assertEqual(rows[0][-2], "median_client_feedback_decisions_per_batch")
        self.assertEqual([row[-2] for row in rows[1:]], ["2.00"] * 4)
        # Four named actors, one decision each: median 1.00 by hand.
        self.assertEqual(rows[0][-1], "median_all_client_feedback_decisions_per_actor")
        self.assertEqual([row[-1] for row in rows[1:]], ["1.00"] * 4)


if __name__ == "__main__":
    unittest.main()
