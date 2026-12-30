"""Printable payout batch sheet, same numbers as screen and CSV.

Hand-calculated first: Sara 20 h x 50 = 1000.00, Omar 10 h x 40 =
400.00, =Mona 5 h x 0 = 0.00; total 1400.00 EGP. Paying Sara is
paid 1000.00, remaining 400.00, 71.43%. A zero-total batch shows
the paid percent undefined, never 0. A cancelled batch prints named
cancelled. Unknown batch is 404. The sheet has no form.
"""

import unittest

from tests.http_helper import HttpDay


class PayoutPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.ids = {}
        for name in ("Sara", "Omar", "=Mona"):
            row, _ = self.store.add_labeler(name)
            self.ids[name] = row["id"]
        self.statement_id = self.store.create_wage_statement(
            "2026-12-21", "2026-12-27", "EGP", "2", created_by="QA lead"
        )
        for name, hours, rate in (
            ("Sara", "20", "50"),
            ("Omar", "10", "40"),
            ("=Mona", "5", "0"),
        ):
            self.store.add_wage_entry(
                self.statement_id,
                self.ids[name],
                hours,
                rate,
                recorded_by="QA lead",
            )
        self.batch_id = self.store.create_payout_batch(
            self.statement_id, "PAY-3457", "=bank transfer", "QA lead"
        )
        batch = self.store.get_payout_batch(self.batch_id)
        assert batch is not None
        lines = {line["labeler_name"]: line["id"] for line in batch["lines"]}
        self.store.mark_payout_paid(
            self.batch_id, lines["Sara"], "2026-12-28", "<QA>", "TXN-1"
        )

    def tearDown(self) -> None:
        self.day.close()

    def test_print_sheet_same_numbers_no_form(self) -> None:
        day = self.day
        status, page = day.get(f"/payout/{self.batch_id}")
        self.assertEqual(status, 200)
        self.assertIn(f'href="/payout/{self.batch_id}/print"', page)
        status, printed = day.get(f"/payout/{self.batch_id}/print")
        self.assertEqual(status, 200)
        for needle in (
            "PAY-3457",
            "1400.00",
            "1000.00",
            "400.00",
            "71.43%",
            "Sara",
            "Omar",
            "=Mona",
            "paid 2026-12-28 by &lt;QA&gt; (TXN-1)",
            "pending",
            "Prepared by / date",
            "Reviewed by / date",
            "@media print",
        ):
            self.assertIn(needle, printed)
        for banned in ("<form", "<input", "<button", "<select"):
            self.assertNotIn(banned, printed)
        status, raw, _ = day.request("GET", f"/payout/{self.batch_id}.csv")
        self.assertEqual(status, 200)
        text = raw.decode("utf-8")
        self.assertIn("'=Mona,0.00,EGP,pending", text)
        self.assertIn("Paid,1000.00,EGP,71.43%", text)

    def test_zero_total_undefined_and_cancelled_named(self) -> None:
        store, day = self.store, self.day
        zero_id = store.create_wage_statement(
            "2027-01-04", "2027-01-10", "EGP", "2", created_by="QA lead"
        )
        store.add_wage_entry(
            zero_id, self.ids["=Mona"], "5", "0", recorded_by="QA lead"
        )
        zero_batch = store.create_payout_batch(zero_id, "PAY-zero", "cash", "QA lead")
        status, printed = day.get(f"/payout/{zero_batch}/print")
        self.assertEqual(status, 200)
        self.assertIn("undefined", printed)
        # Sara is paid, so she goes pending again before cancelling;
        # the cancelled sheet then shows paid 0.00, percent 0.00%.
        batch = store.get_payout_batch(self.batch_id)
        assert batch is not None
        lines = {line["labeler_name"]: line["id"] for line in batch["lines"]}
        store.mark_payout_pending(
            self.batch_id, lines["Sara"], reason="bank returned it", actor="QA lead"
        )
        store.cancel_payout_batch(self.batch_id, reason="wrong period", actor="QA lead")
        status, printed = day.get(f"/payout/{self.batch_id}/print")
        self.assertEqual(status, 200)
        self.assertIn("cancelled", printed)
        self.assertIn("wrong period", printed)
        self.assertIn("0.00%", printed)
        status, _ = day.get("/payout/999999/print")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
