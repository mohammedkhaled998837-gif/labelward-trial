"""Printable delivery checklist decisions register and CSV.

Hand-calculated first: batch A item "=Sign-off <3976>" owner Lead
due 2027-02-10 missing, item "Archive" owner Mona3976 due
2027-02-11 missing. The sign-off item is corrected to done on
2027-02-09 by "=Lead <3976>" with reason "=client <3976> signed",
Archive is withdrawn by Karim3976 and restored by Dana3976, and
batch B's item is withdrawn by Lina3976. The register is
Decisions 4 = corrected 1 + withdrawn 2 + restored 1, newest
first, each row naming the batch, the item as recorded now, the
old and new values, the reason, and who decided. Empty is
Decisions 0 named, CSV header only. Markup is escaped and CSV
formula cells are escaped.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class DeliveryChecklistDecisionsPrintTest(unittest.TestCase):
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
        status, sheet = day.get("/delivery-checklist/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable delivery checklist decisions", sheet)
        self.assertIn("Decisions 0", sheet)
        self.assertIn("No delivery checklist decision has been recorded", sheet)
        self.assertNotIn("<form", sheet)
        self.assertNotIn("<input", sheet)
        status, raw = day.get("/delivery-checklist/decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)

        batch_a = self.batch("checklist-a3976")
        signoff = store.add_delivery_checklist_item(
            batch_a, "=Sign-off <3976>", "Lead", "2027-02-10", "missing", "Lead"
        )
        archive = store.add_delivery_checklist_item(
            batch_a, "Archive", "Mona3976", "2027-02-11", "missing", "Lead"
        )
        store.correct_delivery_checklist_item(
            batch_a,
            signoff,
            "=Sign-off <3976>",
            "Lead",
            "2027-02-10",
            "done",
            "=client <3976> signed",
            "=Lead <3976>",
            done_date="2027-02-09",
            done_by="=Lead <3976>",
        )
        store.withdraw_delivery_checklist_item(
            batch_a, archive, "archive not needed", "Karim3976"
        )
        store.restore_delivery_checklist_item(
            batch_a, archive, "archive needed again", "Dana3976"
        )
        batch_b = self.batch("checklist-b3976")
        other = store.add_delivery_checklist_item(
            batch_b, "Handover", "Lead", "2027-02-12", "missing", "Lead"
        )
        store.withdraw_delivery_checklist_item(
            batch_b, other, "handover dropped", "Lina3976"
        )

        status, screen = day.get(f"/batch/{batch_a}/delivery-checklist")
        self.assertEqual(status, 200)
        self.assertIn("/delivery-checklist/decisions/print", screen)
        self.assertIn("/delivery-checklist/decisions.csv", screen)

        status, sheet = day.get("/delivery-checklist/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 4", sheet)
        self.assertIn("Corrected 1", sheet)
        self.assertIn("Withdrawn 2", sheet)
        self.assertIn("Restored 1", sheet)
        self.assertIn("checklist-a3976", sheet)
        self.assertIn("checklist-b3976", sheet)
        self.assertIn("=Sign-off &lt;3976&gt;", sheet)
        self.assertIn("=client &lt;3976&gt; signed", sheet)
        self.assertNotIn("<3976>", sheet)
        self.assertNotIn("<form", sheet)
        # Newest first: Lina3976, Dana3976, Karim3976, Lead.
        positions = [
            sheet.index(name) for name in ("Lina3976", "Dana3976", "Karim3976", "=Lead")
        ]
        self.assertEqual(positions, sorted(positions))

        status, raw = day.get("/delivery-checklist/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            [
                "action",
                "batch",
                "item",
                "old_value",
                "new_value",
                "reason",
                "by",
                "when",
                "median_delivery_checklist_decisions_per_batch",
                "median_all_delivery_checklist_decisions_per_actor",
            ],
        )
        self.assertEqual(len(rows), 5)
        # Batch A 3 decisions, batch B 1: median 2.00 on every row.
        self.assertEqual([r[8] for r in rows[1:]], ["2.00"] * 4)
        # Four named actors recorded one decision each: actor
        # median 1.00 on every row.
        self.assertEqual([r[9] for r in rows[1:]], ["1.00"] * 4)
        self.assertEqual(
            [r[0] for r in rows[1:]],
            ["withdrawn", "restored", "withdrawn", "corrected"],
        )
        self.assertEqual(rows[4][2], "'=Sign-off <3976>")
        self.assertEqual(rows[4][5], "'=client <3976> signed")
        self.assertEqual(rows[4][6], "'=Lead <3976>")
        self.assertEqual(rows[1][6], "Lina3976")


if __name__ == "__main__":
    unittest.main()
