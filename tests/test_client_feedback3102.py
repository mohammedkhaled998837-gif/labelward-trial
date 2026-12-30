"""Client feedback on a delivered batch, recorded by the leader.

Hand-calculated first: four feedback items — blocking open, major
open, minor addressed, major addressed — are standing 4, open 2,
addressed 2, addressed share 50.00%, open by severity blocking 1,
major 1, minor 0. Correcting the blocking item to addressed leaves
open 1, addressed 3, 75.00%. Withdrawing the addressed minor item
leaves standing 3, addressed 2, 66.67%, withdrawn 1; restoring
returns 4 / 3 / 75.00%. No feedback at all has share undefined,
never 0. Severity is recorded by the leader, nothing preselected,
and no response deadline is invented.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from labelward.store_common import StoreError
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class ClientFeedbackTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\nt-1,one\nt-2,two\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "feedback-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id

    def tearDown(self) -> None:
        self.day.close()

    def add(self, reference: str, severity: str, state: str, **kw: str) -> int:
        return int(
            self.store.add_client_feedback(
                self.batch_id,
                reference,
                "2027-01-15",
                f"summary for {reference}",
                severity,
                state,
                "QA lead",
                **kw,
            )
        )

    def test_open_by_severity_and_addressed_share(self) -> None:
        store, day, batch_id = self.store, self.day, self.batch_id
        empty = store.client_feedback(batch_id)
        self.assertEqual(empty["standing"], 0)
        self.assertIsNone(empty["percent_addressed"])

        blocking = self.add("CF-1", "blocking", "open")
        self.add("CF-2", "major", "open")
        minor = self.add(
            "CF-3",
            "minor",
            "addressed",
            addressed_date="2027-01-16",
            addressed_by="Sara",
            response="labels fixed and resent",
        )
        self.add(
            "=CF-4",
            "major",
            "addressed",
            addressed_date="2027-01-17",
            addressed_by="Omar",
            response="report corrected",
        )
        report = store.client_feedback(batch_id)
        self.assertEqual(
            (report["standing"], report["open"], report["addressed"]), (4, 2, 2)
        )
        self.assertEqual(str(report["percent_addressed"]), "50.00")
        self.assertEqual(
            report["open_by_severity"],
            {"blocking": 1, "major": 1, "minor": 0},
        )
        self.assertEqual(report["open_references"], ["CF-1", "CF-2"])

        store.correct_client_feedback(
            batch_id,
            blocking,
            "CF-1",
            "2027-01-15",
            "summary for CF-1",
            "blocking",
            "addressed",
            "client accepted the fix",
            "QA lead",
            addressed_date="2027-01-18",
            addressed_by="Sara",
            response="re-delivered with corrections",
        )
        report = store.client_feedback(batch_id)
        self.assertEqual((report["open"], report["addressed"]), (1, 3))
        self.assertEqual(str(report["percent_addressed"]), "75.00")
        self.assertEqual(
            report["open_by_severity"],
            {"blocking": 0, "major": 1, "minor": 0},
        )

        store.withdraw_client_feedback(batch_id, minor, "duplicate report", "QA lead")
        report = store.client_feedback(batch_id)
        self.assertEqual(
            (report["standing"], report["addressed"], report["withdrawn"]),
            (3, 2, 1),
        )
        self.assertEqual(str(report["percent_addressed"]), "66.67")
        store.restore_client_feedback(batch_id, minor, "report stands", "QA lead")
        report = store.client_feedback(batch_id)
        self.assertEqual((report["standing"], report["addressed"]), (4, 3))
        self.assertEqual(str(report["percent_addressed"]), "75.00")

        status, page = day.get(f"/batch/{batch_id}/client-feedback")
        self.assertEqual(status, 200)
        self.assertIn("Client feedback", page)
        self.assertIn("75.00%", page)
        self.assertIn("blocking", page)
        # Severity and state are the leader's choice, none preselected.
        self.assertNotIn('value="blocking" selected', page)
        self.assertNotIn('value="open" selected', page)
        status, batch_page = day.get(f"/batch/{batch_id}")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{batch_id}/client-feedback", batch_page)

        status, raw = day.get(f"/batch/{batch_id}/client-feedback.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertEqual(len(rows), 4)
        self.assertEqual({r["percent_addressed"] for r in rows}, {"75.00"})
        self.assertEqual({r["open"] for r in rows}, {"1"})
        # A formula-shaped reference is escaped in the export.
        self.assertIn("'=CF-4", {r["reference"] for r in rows})

    def test_refusals_name_the_problem_and_save_nothing(self) -> None:
        store, batch_id = self.store, self.batch_id
        self.add("CF-1", "major", "open")
        addressed = {
            "addressed_date": "2027-01-16",
            "addressed_by": "Sara",
            "response": "fixed",
        }
        bad = [
            ("cf-1", "major", "open", {}),  # same reference, other case
            ("", "major", "open", {}),
            ("CF-9", "", "open", {}),
            ("CF-9", "critical", "open", {}),
            ("CF-9", "major", "", {}),
            ("CF-9", "major", "closed", {}),
            ("CF-9", "major", "addressed", {}),
            ("CF-9", "major", "addressed", {"addressed_date": "2027-01-16"}),
            ("CF-9", "major", "open", addressed),
            (
                "CF-9",
                "major",
                "addressed",
                {**addressed, "addressed_date": "2027-01-14"},
            ),
        ]
        for reference, severity, state, kw in bad:
            with self.assertRaises(StoreError, msg=(reference, severity, state)):
                self.add(reference, severity, state, **kw)
        with self.assertRaises(StoreError):
            store.add_client_feedback(
                batch_id, "CF-9", "", "summary", "major", "open", "QA lead"
            )
        with self.assertRaises(StoreError):
            store.add_client_feedback(
                batch_id, "CF-9", "2027-01-15", "", "major", "open", "QA lead"
            )
        with self.assertRaises(StoreError):
            store.add_client_feedback(
                999999, "CF-9", "2027-01-15", "s", "major", "open", "QA lead"
            )
        report = store.client_feedback(batch_id)
        self.assertEqual((report["standing"], report["open"]), (1, 1))


if __name__ == "__main__":
    unittest.main()
