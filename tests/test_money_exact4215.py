"""Wage money stays exact past the default Decimal context.

Worked example first: (10^21 - 1)^2 is twenty 9s, an 8, twenty
0s and a 1, so 999999999999999999999 hours at the same hourly rate
pays exactly that integer with .00 at 2 declared places. Long
typed hours 123456789012345678901234567890 at rate 1 pay the same
integer, and the typed hours are stored verbatim, never rounded
by the arithmetic context. The statement total is the sum of the
two rounded lines, digit for digit.
"""

import datetime
import unittest
from datetime import date, timedelta
from unittest import mock

from labelward import store_common
from tests.http_helper import HttpDay

HUGE = "999999999999999999999"
HUGE_PAY = "9" * 20 + "8" + "0" * 20 + "1" + ".00"
LONG_HOURS = "123456789012345678901234567890"


class MoneyExact4215Test(unittest.TestCase):
    def setUp(self) -> None:
        # Real today, not the suite pin: the period ends and is
        # paid on the real day, which must not read as future.
        real_today = mock.patch.object(store_common, "today", datetime.date.today)
        real_today.start()
        self.addCleanup(real_today.stop)
        self.day = HttpDay()
        self.store = self.day.store
        self.sara, _ = self.store.add_labeler("Sara")
        self.omar, _ = self.store.add_labeler("Omar")

    def tearDown(self) -> None:
        self.day.close()

    def test_huge_wage_money_reads_back_exact(self) -> None:
        today = date.today()
        statement_id = self.store.create_wage_statement(
            (today - timedelta(days=30)).isoformat(),
            today.isoformat(),
            "EGP",
            "2",
            created_by="lead",
        )
        self.store.add_wage_entry(
            statement_id, self.sara["id"], HUGE, HUGE, recorded_by="lead"
        )
        self.store.add_wage_entry(
            statement_id, self.omar["id"], LONG_HOURS, "1", recorded_by="lead"
        )

        statement = self.store.get_wage_statement(statement_id)
        assert statement is not None
        pays = {e["labeler_name"]: e["pay"] for e in statement["entries"]}
        self.assertEqual(pays["Sara"], HUGE_PAY)
        self.assertEqual(pays["Omar"], LONG_HOURS + ".00")
        hours = {e["labeler_name"]: e["hours"] for e in statement["entries"]}
        self.assertEqual(hours["Omar"], LONG_HOURS)
        # Total is the exact sum of the two rounded lines.
        from decimal import Decimal, localcontext

        with localcontext() as ctx:
            ctx.prec = 80
            expected = format(Decimal(HUGE_PAY) + Decimal(LONG_HOURS + ".00"), "f")
        self.assertEqual(statement["total_pay"], expected)

        # The list page data and the accountant CSV read back too.
        listed = self.store.list_wage_statements()
        self.assertEqual([s["id"] for s in listed], [statement_id])
        csv_text = self.store.wage_statement_csv(statement_id).decode()
        self.assertIn(HUGE_PAY, csv_text)
        self.assertIn(expected, csv_text)

        # The payout snapshot carries the same exact total.
        batch_id = self.store.create_payout_batch(statement_id, "DEC", "bank", "lead")
        batch = self.store.get_payout_batch(batch_id)
        assert batch is not None
        self.assertEqual(batch["total"], expected)
        self.assertEqual(batch["remaining"], expected)

    def test_huge_payout_and_corrections_pages_read_back_exact(self) -> None:
        today = date.today()
        statement_id = self.store.create_wage_statement(
            (today - timedelta(days=30)).isoformat(),
            today.isoformat(),
            "EGP",
            "2",
            created_by="lead",
        )
        self.store.add_wage_entry(
            statement_id, self.sara["id"], HUGE, HUGE, recorded_by="lead"
        )
        self.store.add_wage_entry(
            statement_id, self.omar["id"], "1", "1", recorded_by="lead"
        )
        batch_id = self.store.create_payout_batch(statement_id, "DEC", "bank", "lead")

        # Payout batches print: standing totals are the huge pay
        # plus Omar's 1.00, nothing paid, the same remaining.
        status, page = self.day.get(f"/wages/{statement_id}/payouts/print")
        self.assertEqual(status, 200)
        # Huge pay + 1.00: same digits, final 1 becomes 2.
        self.assertIn(HUGE_PAY[:-4] + "2.00", page)
        self.assertIn("0.00", page)

        # Paying Sara's huge line leaves exactly Omar's 1.00:
        # negating the huge paid total must not round it first.
        batch = self.store.get_payout_batch(batch_id)
        assert batch is not None
        sara_line = next(
            line for line in batch["lines"] if line["labeler_name"] == "Sara"
        )
        self.store.mark_payout_paid(
            batch_id, sara_line["id"], today.isoformat(), "lead", "REF-1"
        )
        batch = self.store.get_payout_batch(batch_id)
        assert batch is not None
        self.assertEqual(batch["paid_total"], HUGE_PAY)
        self.assertEqual(batch["remaining"], "1.00")

        # Correct the rate to 1: new pay is the typed hours at 1,
        # 21 nines with .00; the change is new - old exactly.
        statement = self.store.get_wage_statement(statement_id)
        assert statement is not None
        entry_id = next(
            e["id"] for e in statement["entries"] if e["labeler_name"] == "Sara"
        )
        self.store.correct_wage_entry(
            statement_id,
            entry_id,
            HUGE,
            "1",
            reason="rate was typed wrong",
            actor="lead",
        )
        new_pay = "9" * 21 + ".00"
        from decimal import Decimal, localcontext

        with localcontext() as ctx:
            ctx.prec = 80
            change = Decimal(new_pay) - Decimal(HUGE_PAY)
        change_text = format(change, "f")
        signed_change = format(change, "+f")

        status, page = self.day.get(f"/wages/{statement_id}/corrections/print")
        self.assertEqual(status, 200)
        self.assertIn(HUGE_PAY, page)
        self.assertIn(new_pay, page)
        self.assertIn(signed_change, page)

        status, csv_text = self.day.get(f"/wages/{statement_id}/corrections.csv")
        self.assertEqual(status, 200)
        self.assertIn(HUGE_PAY, csv_text)
        self.assertIn(new_pay, csv_text)
        self.assertIn(change_text, csv_text)


if __name__ == "__main__":
    unittest.main()
