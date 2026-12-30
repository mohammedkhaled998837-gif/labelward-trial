"""Printable all-batch batch-identity decisions register and CSV.

Hand-calculated first: Alpha4040 renamed to Alpha Renamed4040 by
"=Lead <4040>", Beta4040 renamed to Beta Renamed4040 by Mona4040,
Gamma4040 deleted by typing its name (no actor recorded; the
detail names it). The register is Decisions 3 = Renamed 2 +
Deleted 1, newest first deleted, Mona4040, =Lead <4040>, each row
naming the batch as recorded now ("not recorded" once deleted,
the detail still naming it), the decision, the recorded detail,
and who decided. Empty is Decisions 0 named, CSV header only.
Markup is escaped and CSV formula cells are escaped.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class AllBatchIdentityDecisionsPrintTest(unittest.TestCase):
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

    def test_register_across_batches(self) -> None:
        status, sheet = self.day.get("/batch-identity-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable batch-identity decisions", sheet)
        self.assertIn("Decisions 0 = Renamed 0 + Deleted 0", sheet)
        self.assertIn("No batch-identity decision has been recorded", sheet)
        self.assertNotIn("<form", sheet)
        status, raw = self.day.get("/batch-identity-decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)

        alpha = self.batch("Alpha4040")
        self.store.rename_batch(alpha, "Alpha Renamed4040", "=Lead <4040>")
        beta = self.batch("Beta4040")
        self.store.rename_batch(beta, "Beta Renamed4040", "Mona4040")
        gamma = self.batch("Gamma4040")
        self.store.delete_batch(gamma, "Gamma4040")

        status, sheet = self.day.get("/batch-identity-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 3 = Renamed 2 + Deleted 1", sheet)
        self.assertIn("Alpha Renamed4040", sheet)
        self.assertIn("Beta Renamed4040", sheet)
        self.assertIn("batch &#x27;Gamma4040&#x27; import reversed", sheet)
        self.assertIn("=Lead &lt;4040&gt;", sheet)
        self.assertNotIn("=Lead <4040>", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        order = [sheet.index(name) for name in ("Gamma4040", "Mona4040", "Lead")]
        self.assertEqual(order, sorted(order))

        status, page = self.day.get(f"/batch/{alpha}")
        self.assertEqual(status, 200)
        self.assertIn("/batch-identity-decisions/print", page)
        self.assertIn("/batch-identity-decisions.csv", page)

        status, raw = self.day.get("/batch-identity-decisions.csv")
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
                "median_batch_identity_decisions_per_batch",
                "median_all_batch_identity_decisions_per_actor",
            ],
        )
        self.assertEqual([row[5] for row in rows[1:]], ["1.00"] * 3)
        self.assertEqual([row[6] for row in rows[1:]], ["1.00"] * 3)
        self.assertEqual(len(rows), 4)
        self.assertEqual(
            [row[0] for row in rows[1:]],
            ["not recorded", "Beta Renamed4040", "Alpha Renamed4040"],
        )
        self.assertEqual(
            [row[1] for row in rows[1:]], ["deleted", "renamed", "renamed"]
        )
        self.assertEqual(
            [row[3] for row in rows[1:]],
            ["not recorded", "Mona4040", "'=Lead <4040>"],
        )
        self.assertEqual(rows[1][2], "batch 'Gamma4040' import reversed")


if __name__ == "__main__":
    unittest.main()
