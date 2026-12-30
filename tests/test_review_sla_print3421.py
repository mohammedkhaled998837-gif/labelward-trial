"""Printable review turnaround sheet, hand-calculated first.

Target 3 days effective 2027-02-01, basis client contract.
=RV-1 ready 2027-02-02 reviewed 2027-02-04: 2 days, within.
RV-2 ready 2027-02-02 reviewed 2027-02-06: 4 days, over.
RV-3 ready 2027-02-03 pending. RV-4 reviewed in 1 day then
withdrawn, named and out of every count. Standing 3, withdrawn 1,
reviewed 2, pending 1 (RV-3), within 1, over 1 (RV-2), share
within 50.00%, average (2+4)/2 = 3.00 days, longest 4. The print
sheet reads the same report as the screen and CSV: header + 4 CSV
rows, '=RV-1 escaped, percent 50.00 and target 3 on every row.
Empty batch: share undefined, no packets, no target invented.
Unknown batch 404. No form on the print sheet.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class ReviewSlaPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        rows = "\n".join(f"t-{i},text {i}" for i in range(1, 7))
        result = parse_csv(f"id,text\n{rows}\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "review-sla-print-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id

    def tearDown(self) -> None:
        self.day.close()

    def test_print_sheet_matches_screen_and_csv(self) -> None:
        store, batch_id = self.store, self.batch_id
        store.add_review_sla_target(
            batch_id,
            "3",
            "client contract review clause",
            "QA lead",
            "2027-02-01",
            "QA lead",
        )
        store.add_review_sla_entry(
            batch_id,
            "=RV-1",
            "2027-02-02",
            "reviewed",
            "Lina",
            "QA lead",
            reviewed_date="2027-02-04",
        )
        store.add_review_sla_entry(
            batch_id,
            "RV-2",
            "2027-02-02",
            "reviewed",
            "Omar",
            "QA lead",
            reviewed_date="2027-02-06",
        )
        store.add_review_sla_entry(
            batch_id, "RV-3", "2027-02-03", "pending", "Lina", "QA lead"
        )
        rv4 = store.add_review_sla_entry(
            batch_id,
            "RV-4",
            "2027-02-02",
            "reviewed",
            "Omar",
            "QA lead",
            reviewed_date="2027-02-03",
        )
        store.withdraw_review_sla_entry(batch_id, rv4, "packet sent twice", "QA lead")
        report = store.review_sla(batch_id)
        self.assertEqual(
            (report["standing_entries"], report["withdrawn_entries"]),
            (3, 1),
        )
        self.assertEqual((report["reviewed"], report["pending"]), (2, 1))
        self.assertEqual((report["within"], report["over"]), (1, 1))
        self.assertEqual(str(report["percent_within"]), "50.00")
        self.assertEqual(str(report["average_days"]), "3.00")
        self.assertEqual(report["longest_days"], 4)

        status, screen = self.day.get(f"/batch/{batch_id}/review-sla")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{batch_id}/review-sla/print", screen)

        status, page = self.day.get(f"/batch/{batch_id}/review-sla/print")
        self.assertEqual(status, 200)
        self.assertIn("Review turnaround sheet", page)
        self.assertIn("50.00%", page)
        self.assertIn("3.00", page)
        self.assertIn("=RV-1", page)
        self.assertIn("RV-2", page)
        self.assertIn("RV-3", page)
        self.assertIn("RV-4", page)
        self.assertIn("withdrawn", page)
        self.assertIn("client contract review clause", page)
        self.assertIn("Prepared by", page)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, page)

        status, raw = self.day.get(f"/batch/{batch_id}/review-sla.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertEqual(len(rows), 4)
        self.assertEqual({r["percent_within"] for r in rows}, {"50.00"})
        self.assertEqual({r["target_days"] for r in rows}, {"3"})
        self.assertIn("'=RV-1", {r["reference"] for r in rows})

    def test_empty_and_unknown(self) -> None:
        status, page = self.day.get(f"/batch/{self.batch_id}/review-sla/print")
        self.assertEqual(status, 200)
        self.assertIn("undefined", page)
        self.assertIn("none recorded", page)
        self.assertIn("No review packets recorded", page)
        self.assertNotIn("<form", page)
        status, _ = self.day.get("/batch/999999/review-sla/print")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
