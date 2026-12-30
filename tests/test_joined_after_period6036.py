"""Joined after the period: named, never silently vanished.

Worked out first: Sara 10 h x 100 = 1000.00 for 2026-12-21 to
2026-12-27. Omar registered with joined date 2026-12-30 (after
the period) and no entry: he stays named "joined 2026-12-30,
after this period" on screen, print, and CSV, and is not in
the 1000.00 total. Mona left 2026-12-01, before the period:
she is the only one not named.
"""

import unittest
from collections.abc import Mapping

from tests.http_helper import FieldValue, HttpDay


class JoinedAfterPeriodTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.sara, _ = self.store.add_labeler("Sara", "2026-12-01")
        self.store.add_labeler("Omar", "2026-12-30")
        mona, _ = self.store.add_labeler("Mona", "2026-11-01")
        self.store.mark_labeler_left(mona["id"], "moved away", "QA lead", "2026-12-01")

    def tearDown(self) -> None:
        self.day.close()

    def post_ok(self, path: str, fields: Mapping[str, FieldValue]) -> None:
        status, _, location = self.day.post_form(path, fields, referer="/wages")
        self.assertEqual(status, 303, path)
        self.assertNotIn("err=", location or "", path)

    def test_joined_after_period_named_everywhere_left_before_hidden(self) -> None:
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
        )
        statement = self.store.get_wage_statement(statement_id)
        assert statement is not None
        self.assertEqual(statement["total_pay"], "1000.00")
        self.assertEqual(
            self.store.wage_statement_missing_labelers(statement_id),
            ["Omar (joined 2026-12-30, after this period)"],
        )
        sentence = "joined 2026-12-30, after this period"
        for path in (
            f"/wages/{statement_id}",
            f"/wages/{statement_id}/print",
            f"/wages/{statement_id}.csv",
        ):
            status, body = self.day.get(path)
            self.assertEqual(status, 200, path)
            self.assertIn("Omar", body, path)
            self.assertIn(sentence, body, path)
            self.assertIn("1000.00", body, path)
            if "print" in path or path.endswith(".csv"):
                self.assertNotIn("Mona", body, path)


if __name__ == "__main__":
    unittest.main()
