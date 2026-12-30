"""Wage rounding audit, hand-calculated first (queue job 12).

Currency EGP and 2 decimal places declared by the leader.
Amina 1 h x 10.005 = 10.005 -> 10.01 (half-up per line).
Bilal 1 h x 10.005 = 10.005 -> 10.01.
Carim 3 h x 3.335 = 10.005 -> 10.01.
Printed lines sum to 30.03, and the printed total is 30.03.
The unrounded sum 30.015 would round to 30.02, so the total is
the sum of the rounded lines, never a second rounding.
"""

import unittest

from tests.http_helper import HttpDay


class WageRoundingTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.ids = {}
        for name in ("Amina", "Bilal", "Carim"):
            labeler, _ = self.store.add_labeler(name)
            self.ids[name] = labeler["id"]

    def tearDown(self) -> None:
        self.day.close()

    def test_half_piastre_lines_sum_to_printed_total(self) -> None:
        status, _, _ = self.day.post_form(
            "/wages",
            {
                "period_start": "2026-12-21",
                "period_end": "2026-12-27",
                "currency": "EGP",
                "decimal_places": "2",
                "created_by": "QA lead",
            },
            referer="/wages",
        )
        self.assertEqual(status, 303)
        statement_id = int(self.store.list_wage_statements()[0]["id"])
        for name, hours, rate in (
            ("Amina", "1", "10.005"),
            ("Bilal", "1", "10.005"),
            ("Carim", "3", "3.335"),
        ):
            status, _, _ = self.day.post_form(
                f"/wages/{statement_id}/entries",
                {
                    "labeler_id": str(self.ids[name]),
                    "hours": hours,
                    "hourly_rate": rate,
                    "recorded_by": "QA lead",
                },
                referer=f"/wages/{statement_id}",
            )
            self.assertEqual(status, 303, name)

        statement = self.store.get_wage_statement(statement_id)
        assert statement is not None
        pays = [entry["pay"] for entry in statement["entries"]]
        self.assertEqual(pays, ["10.01", "10.01", "10.01"])
        self.assertEqual(statement["total_pay"], "30.03")
        self.assertEqual(statement["total_hours"], "5")

        for path in (f"/wages/{statement_id}", f"/wages/{statement_id}/print"):
            status, page = self.day.get(path)
            self.assertEqual(status, 200, path)
            self.assertEqual(page.count("10.01"), 3, path)
            self.assertIn("30.03", page, path)
            self.assertNotIn("30.02", page, path)

        status, raw, _ = self.day.request("GET", f"/wages/{statement_id}.csv")
        self.assertEqual(status, 200)
        text = raw.decode() if isinstance(raw, bytes) else raw
        for line in (
            "Amina,1,10.005,EGP,10.01",
            "Bilal,1,10.005,EGP,10.01",
            "Carim,3,3.335,EGP,10.01",
            "Total,5,,EGP,30.03",
        ):
            self.assertIn(line, text)


if __name__ == "__main__":
    unittest.main()
