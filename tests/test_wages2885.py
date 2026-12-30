"""Hours and pay per labeler, hand-calculated first.

Period 2026-12-21..2026-12-27, currency EGP typed by the leader,
2 decimal places declared by the leader:
Sara 37.5 h x 120.00 = 4500.00.
Omar 32.25 h x 95.50 = 3079.875 -> 3079.88 (half-up per line).
Totals: 69.75 hours, 7579.88 pay (sum of the rounded lines).
Correcting Omar to 30 h: 2865.00; totals 67.5 hours, 7365.00.
Cancelling Sara: 30 hours, 2865.00, 1 excluded; restoring returns.
"""

import csv
import io
import unittest
from collections.abc import Mapping

from labelward.store_common import StoreError
from tests.http_helper import FieldValue, HttpDay


class WagesTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.sara, _ = self.store.add_labeler("Sara")
        self.omar, _ = self.store.add_labeler("Omar")

    def tearDown(self) -> None:
        self.day.close()

    def post(
        self, path: str, fields: Mapping[str, FieldValue], referer: str = "/wages"
    ) -> str | None:
        status, _, location = self.day.post_form(path, fields, referer=referer)
        self.assertEqual(status, 303, path)
        self.assertNotIn("err=", location or "", path)
        return str(location) if location is not None else None

    def make_statement(self) -> int:
        self.post(
            "/wages",
            {
                "period_start": "2026-12-21",
                "period_end": "2026-12-27",
                "currency": "EGP",
                "decimal_places": "2",
                "created_by": "QA lead",
            },
        )
        return int(self.store.list_wage_statements()[0]["id"])

    def add(self, statement_id: int, labeler_id: int, hours: str, rate: str) -> None:
        self.post(
            f"/wages/{statement_id}/entries",
            {
                "labeler_id": str(labeler_id),
                "hours": hours,
                "hourly_rate": rate,
                "recorded_by": "QA lead",
            },
            f"/wages/{statement_id}",
        )

    def test_statement_screen_export_and_corrections(self) -> None:
        statement_id = self.make_statement()
        self.add(statement_id, self.sara["id"], "37.5", "120.00")
        self.add(statement_id, self.omar["id"], "32.25", "95.50")

        statement = self.store.get_wage_statement(statement_id)
        assert statement is not None
        self.assertEqual(statement["currency"], "EGP")
        self.assertEqual(statement["total_hours"], "69.75")
        self.assertEqual(statement["total_pay"], "7579.88")
        pays = {e["labeler_name"]: e["pay"] for e in statement["entries"]}
        self.assertEqual(pays, {"Sara": "4500.00", "Omar": "3079.88"})

        status, page = self.day.get(f"/wages/{statement_id}")
        self.assertEqual(status, 200)
        for text in ("Sara", "4500.00", "Omar", "3079.88", "7579.88", "EGP"):
            self.assertIn(text, page)

        status, raw, _ = self.day.request("GET", f"/wages/{statement_id}.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
        self.assertIn(["Sara", "37.5", "120.00", "EGP", "4500.00", "107.75"], rows)
        self.assertIn(["Omar", "32.25", "95.50", "EGP", "3079.88", "107.75"], rows)
        self.assertIn(["Total", "69.75", "", "EGP", "7579.88", "107.75"], rows)
        self.assertIn(["Period", "2026-12-21", "2026-12-27"], rows)

        entries = {e["labeler_name"]: e for e in statement["entries"]}
        # Correct Omar's hours with a reason; history keeps old and new.
        self.post(
            f"/wages/{statement_id}/entries/{entries['Omar']['id']}/correct",
            {
                "hours": "30",
                "hourly_rate": "95.50",
                "reason": "Timesheet said 30, not 32.25.",
                "actor": "QA lead",
            },
            f"/wages/{statement_id}",
        )
        statement = self.store.get_wage_statement(statement_id)
        assert statement is not None
        self.assertEqual(statement["total_hours"], "67.5")
        self.assertEqual(statement["total_pay"], "7365.00")
        history = self.store.wage_entry_history(entries["Omar"]["id"])
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["old_hours"], "32.25")
        self.assertEqual(history[0]["new_hours"], "30")
        self.assertIn("Timesheet", history[0]["reason"])

        # Cancel Sara, then restore her; totals move and return.
        self.post(
            f"/wages/{statement_id}/entries/{entries['Sara']['id']}/cancel",
            {"reason": "Paid in the previous statement.", "actor": "QA lead"},
            f"/wages/{statement_id}",
        )
        statement = self.store.get_wage_statement(statement_id)
        assert statement is not None
        self.assertEqual(statement["total_hours"], "30")
        self.assertEqual(statement["total_pay"], "2865.00")
        self.assertEqual(statement["cancelled_count"], 1)
        status, raw, _ = self.day.request("GET", f"/wages/{statement_id}.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
        # Omar alone stays payable: 30 x 95.50 = 2865.00, and the
        # median of the one active rate is that rate, 95.50.
        self.assertIn(["Omar", "30", "95.50", "EGP", "2865.00", "95.50"], rows)
        self.assertIn(["Total", "30", "", "EGP", "2865.00", "95.50"], rows)
        # Sara is named as cancelled with her reason, by design, so
        # an unpaid labeler is never an anonymous count; she has no
        # payable row (no row starts with her name).
        self.assertIn(["Cancelled entries excluded", "1"], rows)
        self.assertIn(
            ["Cancelled entry excluded", "Sara", "Paid in the previous statement."],
            rows,
        )
        self.assertNotIn("Sara", [row[0] for row in rows if row])
        self.post(
            f"/wages/{statement_id}/entries/{entries['Sara']['id']}/restore",
            {"reason": "She was not paid before after all.", "actor": "QA lead"},
            f"/wages/{statement_id}",
        )
        statement = self.store.get_wage_statement(statement_id)
        assert statement is not None
        self.assertEqual(statement["total_pay"], "7365.00")
        self.assertEqual(statement["cancelled_count"], 0)

    def test_refusals_name_the_problem_and_save_nothing(self) -> None:
        store = self.store
        with self.assertRaises(StoreError) as caught:
            store.create_wage_statement(
                "2026-12-21", "2026-12-27", "", "2", created_by="QA lead"
            )
        self.assertIn("currency", str(caught.exception))
        with self.assertRaises(StoreError) as caught:
            store.create_wage_statement(
                "2026-12-27", "2026-12-21", "EGP", "2", created_by="QA lead"
            )
        self.assertIn("before", str(caught.exception))
        with self.assertRaises(StoreError) as caught:
            store.create_wage_statement(
                "2026-12-21", "2026-12-27", "EGP", "", created_by="QA lead"
            )
        self.assertIn("decimal places", str(caught.exception))
        self.assertEqual(store.list_wage_statements(), [])

        statement_id = self.make_statement()
        self.add(statement_id, self.sara["id"], "37.5", "120.00")
        with self.assertRaises(StoreError) as caught:
            store.add_wage_entry(
                statement_id, self.sara["id"], "10", "120", recorded_by="QA lead"
            )
        self.assertIn("Sara", str(caught.exception))
        for hours, rate, named in (
            ("0", "120", "hours"),
            ("-5", "120", "hours"),
            ("10", "", "hourly rate"),
            ("10", "-1", "hourly rate"),
            ("", "120", "hours"),
        ):
            with self.assertRaises(StoreError) as caught:
                store.add_wage_entry(
                    statement_id,
                    self.omar["id"],
                    hours,
                    rate,
                    recorded_by="QA lead",
                )
            self.assertIn(named, str(caught.exception))
        statement = store.get_wage_statement(statement_id)
        assert statement is not None
        self.assertEqual(statement["total_pay"], "4500.00")
        self.assertEqual(len(statement["entries"]), 1)

    def test_zero_rate_is_the_leaders_stated_choice(self) -> None:
        statement_id = self.make_statement()
        self.add(statement_id, self.omar["id"], "5", "0")
        statement = self.store.get_wage_statement(statement_id)
        assert statement is not None
        self.assertEqual(statement["entries"][0]["pay"], "0.00")
        self.assertEqual(statement["total_pay"], "0.00")

    def test_cancelled_statement_refuses_entry_changes_and_history_shows(self) -> None:
        statement_id = self.make_statement()
        self.add(statement_id, self.sara["id"], "10", "10")
        entry_id = self.store.get_wage_statement(statement_id)["entries"][0]["id"]
        self.store.correct_wage_entry(
            statement_id, entry_id, "9", "10", reason="timesheet fix", actor="Lead"
        )
        status, page = self.day.get(f"/wages/{statement_id}")
        self.assertEqual(status, 200)
        self.assertIn("timesheet fix", page)
        self.assertIn("10 h x 10", page)
        self.store.cancel_wage_statement(
            statement_id, reason="wrong period", actor="Lead"
        )
        with self.assertRaises(StoreError):
            self.store.correct_wage_entry(
                statement_id, entry_id, "99", "10", reason="sneak", actor="Lead"
            )
        statement = self.store.get_wage_statement(statement_id)
        assert statement is not None
        self.assertEqual(statement["total_pay"], "90.00")
        with self.assertRaises(StoreError):
            self.store.create_wage_statement(
                "2026-12-21", "2026-12-27", "EGP", "9" * 5000, created_by="Lead"
            )


if __name__ == "__main__":
    unittest.main()
