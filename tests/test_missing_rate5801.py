"""Missing rate/currency audit: a cancelled entry is not silent.

Expected figures first. Statement EGP, 2 decimal places declared
by the leader. Sara 10 h x 100 = 1000.00, active. Omar 5 h x 80
= 400.00, then his entry is cancelled ("hours recorded twice"),
so he is unpaid and excluded. Layla is registered with no entry.
Expected total: 1000.00 EGP over 10 hours. Both unpaid labelers
must be named as not in the total on the screen, the print view,
and the CSV alike; an anonymous cancelled count in print/CSV
excludes Omar silently there even though the screen names him.
"""

import csv
import io
import unittest
from collections.abc import Mapping

from tests.http_helper import FieldValue, HttpDay


class CancelledEntryNamedTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.sara, _ = self.store.add_labeler("Sara")
        self.omar, _ = self.store.add_labeler("Omar")
        self.store.add_labeler("Layla")

    def tearDown(self) -> None:
        self.day.close()

    def post_ok(
        self, path: str, fields: Mapping[str, FieldValue], referer: str
    ) -> None:
        status, _, location = self.day.post_form(path, fields, referer=referer)
        self.assertEqual(status, 303, path)
        self.assertNotIn("err=", location or "", path)

    def test_cancelled_and_missing_labelers_named_everywhere(self) -> None:
        self.post_ok(
            "/wages",
            {
                "period_start": "2026-12-21",
                "period_end": "2026-12-27",
                "currency": "EGP",
                "decimal_places": "2",
                "created_by": "QA lead",
            },
            "/wages",
        )
        statement_id = int(self.store.list_wage_statements()[0]["id"])
        for labeler, hours, rate in (
            (self.sara, "10", "100"),
            (self.omar, "5", "80"),
        ):
            self.post_ok(
                f"/wages/{statement_id}/entries",
                {
                    "labeler_id": str(labeler["id"]),
                    "hours": hours,
                    "hourly_rate": rate,
                    "recorded_by": "QA lead",
                },
                f"/wages/{statement_id}",
            )
        statement = self.store.get_wage_statement(statement_id)
        assert statement is not None
        omar_entry = next(
            e for e in statement["entries"] if e["labeler_name"] == "Omar"
        )
        self.post_ok(
            f"/wages/{statement_id}/entries/{omar_entry['id']}/cancel",
            {"reason": "hours recorded twice", "actor": "QA lead"},
            f"/wages/{statement_id}",
        )

        statement = self.store.get_wage_statement(statement_id)
        assert statement is not None
        self.assertEqual(statement["total_pay"], "1000.00")
        self.assertEqual(statement["total_hours"], "10")

        status, page = self.day.get(f"/wages/{statement_id}")
        self.assertEqual(status, 200)
        self.assertIn("Omar", page)
        self.assertIn("hours recorded twice", page)
        self.assertIn("Layla", page)
        self.assertIn("1000.00", page)

        status, printed = self.day.get(f"/wages/{statement_id}/print")
        self.assertEqual(status, 200)
        self.assertIn("Omar", printed)
        self.assertIn("hours recorded twice", printed)
        self.assertIn("Layla", printed)
        self.assertIn("1000.00", printed)

        status, exported = self.day.get(f"/wages/{statement_id}.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(exported)))
        self.assertIn(["Sara", "10", "100", "EGP", "1000.00", "100"], rows)
        self.assertIn(["Total", "10", "", "EGP", "1000.00", "100"], rows)
        self.assertIn(["Cancelled entries excluded", "1"], rows)
        self.assertIn(
            ["Cancelled entry excluded", "Omar", "hours recorded twice"],
            rows,
        )
        self.assertIn(["No entry in this statement", "Layla"], rows)


if __name__ == "__main__":
    unittest.main()
