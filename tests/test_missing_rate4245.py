"""Missing rate/currency audit, hand-calculated first.

Statement EGP, 2 decimal places declared by the leader.
Sara 10 h x 100 = 1000.00. Omar is registered but has no entry
in the statement, so the total by hand is 1000.00 and Omar must
be named as having no entry (not in the total) on the screen,
the print view, and the CSV instead of being silently excluded.
Blank currency, blank decimal places, and blank hourly rate are
each refused by name with nothing saved: no invented default
currency, places, or rate.
"""

import unittest
from collections.abc import Mapping
from urllib.parse import unquote

from tests.http_helper import FieldValue, HttpDay


class MissingRateAuditTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.sara, _ = self.store.add_labeler("Sara")
        self.omar, _ = self.store.add_labeler("Omar")

    def tearDown(self) -> None:
        self.day.close()

    def post_ok(
        self, path: str, fields: Mapping[str, FieldValue], referer: str = "/wages"
    ) -> None:
        status, _, location = self.day.post_form(path, fields, referer=referer)
        self.assertEqual(status, 303, path)
        self.assertNotIn("err=", location or "", path)

    def post_refused(
        self,
        path: str,
        fields: Mapping[str, FieldValue],
        named: str,
        referer: str = "/wages",
    ) -> None:
        status, _, location = self.day.post_form(path, fields, referer=referer)
        self.assertEqual(status, 303, path)
        self.assertIn("err=", location or "", path)
        self.assertIn(named, unquote(location or ""), path)

    def test_blank_currency_places_and_rate_refused_by_name(self) -> None:
        base = {
            "period_start": "2026-12-21",
            "period_end": "2026-12-27",
            "currency": "EGP",
            "decimal_places": "2",
            "created_by": "QA lead",
        }
        self.post_refused("/wages", {**base, "currency": "  "}, "currency is required")
        self.post_refused(
            "/wages", {**base, "decimal_places": ""}, "decimal places is required"
        )
        self.assertEqual(self.store.list_wage_statements(), [])

        self.post_ok("/wages", base)
        statement_id = int(self.store.list_wage_statements()[0]["id"])
        self.post_refused(
            f"/wages/{statement_id}/entries",
            {
                "labeler_id": str(self.sara["id"]),
                "hours": "10",
                "hourly_rate": "",
                "recorded_by": "QA lead",
            },
            "hourly rate is required",
            f"/wages/{statement_id}",
        )
        statement = self.store.get_wage_statement(statement_id)
        assert statement is not None
        self.assertEqual(statement["entries"], [])
        self.assertEqual(statement["total_pay"], "0.00")

    def test_labeler_with_no_entry_named_screen_print_csv(self) -> None:
        self.post_ok(
            "/wages",
            {
                "period_start": "2026-12-21",
                "period_end": "2026-12-27",
                "currency": "EGP",
                "decimal_places": "2",
                "created_by": "QA lead",
            },
        )
        statement_id = int(self.store.list_wage_statements()[0]["id"])
        self.post_ok(
            f"/wages/{statement_id}/entries",
            {
                "labeler_id": str(self.sara["id"]),
                "hours": "10",
                "hourly_rate": "100",
                "recorded_by": "QA lead",
            },
            f"/wages/{statement_id}",
        )

        statement = self.store.get_wage_statement(statement_id)
        assert statement is not None
        self.assertEqual(statement["total_pay"], "1000.00")

        named = "no entry in this statement"
        status, page = self.day.get(f"/wages/{statement_id}")
        self.assertEqual(status, 200)
        self.assertIn(named, page)
        self.assertIn("Omar", page)
        self.assertIn("1000.00", page)

        status, printed = self.day.get(f"/wages/{statement_id}/print")
        self.assertEqual(status, 200)
        self.assertIn(named, printed)
        self.assertIn("Omar", printed)
        self.assertIn("1000.00", printed)

        status, exported = self.day.get(f"/wages/{statement_id}.csv")
        self.assertEqual(status, 200)
        self.assertIn("No entry in this statement,Omar", exported)
        self.assertIn("Total,10,,EGP,1000.00", exported)


if __name__ == "__main__":
    unittest.main()
