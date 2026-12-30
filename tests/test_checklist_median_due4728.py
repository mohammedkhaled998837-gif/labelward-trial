"""Median done-versus-due days on the delivery checklist.

Hand-calculated first: three standing done items due 2027-01-10
and done 2027-01-08 (-2 days), 2027-01-10 (0) and 2027-01-15
(+5) have median 0.00 days beside a 75.00% done share (a fourth
standing item is missing). A withdrawn done item 30 days late is
outside the median. With no standing done item the median is
undefined, never 0. The due dates are the leader's own; no
deadline is imposed.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class ChecklistMedianDueTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\nt-1,one\nt-2,two\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "checklist-median-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id

    def tearDown(self) -> None:
        self.day.close()

    def add(self, item: str, due: str, state: str, **kw: str) -> int:
        return int(
            self.store.add_delivery_checklist_item(
                self.batch_id, item, "Sara", due, state, "QA lead", **kw
            )
        )

    def test_median_done_vs_due_screen_print_csv(self) -> None:
        store, day, batch_id = self.store, self.day, self.batch_id
        empty = store.delivery_checklist(batch_id)
        self.assertIsNone(empty["median_done_vs_due_days"])

        self.add("Early", "2027-01-10", "done", done_date="2027-01-08", done_by="Sara")
        self.add(
            "On time", "2027-01-10", "done", done_date="2027-01-10", done_by="Sara"
        )
        self.add("Late", "2027-01-10", "done", done_date="2027-01-15", done_by="Sara")
        self.add("Still missing", "2027-01-10", "missing")
        withdrawn = self.add(
            "Withdrawn late",
            "2027-01-10",
            "done",
            done_date="2027-02-09",
            done_by="Sara",
        )
        store.withdraw_delivery_checklist_item(
            batch_id, withdrawn, "superseded", "QA lead"
        )

        report = store.delivery_checklist(batch_id)
        self.assertEqual(str(report["percent_done"]), "75.00")
        self.assertEqual(str(report["median_done_vs_due_days"]), "0.00")

        status, page = day.get(f"/batch/{batch_id}/delivery-checklist")
        self.assertEqual(status, 200)
        self.assertIn("median done-versus-due 0.00 days", page)
        status, printed = day.get(f"/batch/{batch_id}/delivery-checklist/print")
        self.assertEqual(status, 200)
        self.assertIn("median done-versus-due 0.00 days", printed)
        status, raw = day.get(f"/batch/{batch_id}/delivery-checklist.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertEqual({r["median_done_vs_due_days"] for r in rows}, {"0.00"})

    def test_even_count_median_averages_middle_pair(self) -> None:
        # Deltas -2 and +5: median (-2 + 5) / 2 = 1.50 days.
        self.add("Early", "2027-01-10", "done", done_date="2027-01-08", done_by="Sara")
        self.add("Late", "2027-01-10", "done", done_date="2027-01-15", done_by="Sara")
        report = self.store.delivery_checklist(self.batch_id)
        self.assertEqual(str(report["median_done_vs_due_days"]), "1.50")


if __name__ == "__main__":
    unittest.main()
