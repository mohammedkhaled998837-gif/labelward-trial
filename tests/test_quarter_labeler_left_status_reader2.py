"""Quarter report standing for a labeler who leaves mid-quarter.

Hand expectation, written before running: April is closed and
issued while Sara is active. Sara leaves on 2027-05-15, then May
and June are issued, then the quarter. The quarter is built from
those issued months, so its labeler line must carry the latest
standing, left, beside her April counts: matched final 1 of 1
(the one April task Sara and Omar both called positive).
"""

from __future__ import annotations

import unittest

from labelward.importers import parse_csv
from labelward.store import Store

LABELS = ["positive", "negative"]


class QuarterLabelerLeftStatusTest(unittest.TestCase):
    def test_quarter_carries_latest_child_standing(self) -> None:
        store = Store(":memory:")
        self.addCleanup(store.close)
        store.add_labeler("Sara", joined_date="2026-01-01")
        store.add_labeler("Omar")
        store.set_fiscal_start_month(4, actor="Lead")
        result = parse_csv("id,text\n1,msg one\n", LABELS)
        self.assertEqual(result["errors"], [])
        batch_id, _ = store.create_batch_from_import(
            "Apr",
            "classification",
            LABELS,
            "csv",
            result,
            recorded_date="2027-04-10",
        )
        sara = store._labeler_id("Sara")
        omar = store._labeler_id("Omar")
        store.assign_batch(batch_id, [sara, omar], 1)
        for labeler in store.list_labelers():
            for assignment in store.assignments_for_labeler(labeler["id"]):
                if assignment["batch_id"] == batch_id:
                    store.submit(
                        assignment["id"],
                        [{"label": "positive", "bbox": None, "coord": None}],
                    )
        store.issue_period(
            "month",
            "2027-04",
            issuer="Lead",
            issued_date="2027-05-02",
            note="April close",
        )
        store.mark_labeler_left(
            sara, "moved to another team", "Lead", left_date="2027-05-15"
        )
        for month in ("2027-05", "2027-06"):
            store.issue_period(
                "month",
                month,
                issuer="Lead",
                issued_date="2027-07-01",
                note="close",
            )
        quarter = store.issue_period(
            "quarter",
            "2027-04",
            issuer="Lead",
            issued_date="2027-07-02",
            note="Q1 close",
        )
        self.assertIsNotNone(quarter)
        assert quarter is not None
        sara_row = quarter["totals"]["per_labeler"]["Sara"]
        self.assertEqual(sara_row["matched_final"], 1)
        self.assertEqual(sara_row["compared_final"], 1)
        self.assertEqual(sara_row["status"], "left")
        self.assertIn(
            "- Sara: matched final 1/1 (left)",
            quarter["report_md"].decode("utf-8"),
        )


if __name__ == "__main__":
    unittest.main()
