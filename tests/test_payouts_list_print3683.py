"""Printable payout batches list for one statement, same rows as screen.

Hand-calculated first: Sara 20 h x 50 = 1000.00, Omar 10 h x 40 =
400.00; statement total 1400.00 EGP. Batch A "=Pay <A>" by
"<bank>", Sara paid: paid 1000.00, remaining 400.00, 71.43%;
Sara marked pending again (bank returned it), then cancelled,
reason "wrong <method>", so batch A shows paid 0.00, 0.00%.
Batch B "PAY-B" cash,
Omar paid: paid 400.00, remaining 1000.00, 28.57%. The list:
batches 2, standing 1, cancelled 1; standing totals total
1400.00, paid 400.00, remaining 1000.00. The cancelled batch is
named with its reason and outside the standing totals. Markup is
escaped on the sheet and the CSV formula cell is escaped. An
empty statement names no payout batches; unknown is 404.
"""

import unittest

from tests.http_helper import HttpDay


class PayoutsListPrint3683Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.ids = {}
        for name in ("Sara", "Omar"):
            row, _ = self.store.add_labeler(name)
            self.ids[name] = row["id"]
        self.statement_id = self.store.create_wage_statement(
            "2026-12-21", "2026-12-27", "EGP", "2", created_by="QA lead"
        )
        for name, hours, rate in (("Sara", "20", "50"), ("Omar", "10", "40")):
            self.store.add_wage_entry(
                self.statement_id,
                self.ids[name],
                hours,
                rate,
                recorded_by="QA lead",
            )
        batch_a = self.store.create_payout_batch(
            self.statement_id, "=Pay <A>", "<bank>", "QA lead"
        )
        batch = self.store.get_payout_batch(batch_a)
        assert batch is not None
        lines = {line["labeler_name"]: line["id"] for line in batch["lines"]}
        self.store.mark_payout_paid(
            batch_a, lines["Sara"], "2026-12-28", "QA lead", "TXN-A"
        )
        self.store.mark_payout_pending(
            batch_a, lines["Sara"], reason="bank returned it", actor="QA lead"
        )
        self.store.cancel_payout_batch(
            batch_a, reason="wrong <method>", actor="QA lead"
        )
        batch_b = self.store.create_payout_batch(
            self.statement_id, "PAY-B", "cash", "QA lead"
        )
        batch = self.store.get_payout_batch(batch_b)
        assert batch is not None
        lines = {line["labeler_name"]: line["id"] for line in batch["lines"]}
        self.store.mark_payout_paid(
            batch_b, lines["Omar"], "2026-12-29", "QA lead", "TXN-B"
        )

    def tearDown(self) -> None:
        self.day.close()

    def test_list_print_and_csv_same_numbers_no_form(self) -> None:
        day = self.day
        status, page = day.get(f"/wages/{self.statement_id}")
        self.assertEqual(status, 200)
        # The screen already carries the hand-calculated numbers.
        self.assertIn("paid 400.00 of 1400.00 EGP, remaining 1000.00", page)
        self.assertIn(f'href="/wages/{self.statement_id}/payouts/print"', page)
        status, printed = day.get(f"/wages/{self.statement_id}/payouts/print")
        self.assertEqual(status, 200)
        for needle in (
            "Printable payout batches",
            "Batches 2",
            "Standing 1",
            "Cancelled 1",
            "=Pay &lt;A&gt;",
            "&lt;bank&gt;",
            "0.00%",
            "cancelled: wrong &lt;method&gt;",
            "PAY-B",
            "cash",
            "28.57%",
            "1400.00",
            "400.00",
            "1000.00",
            "Prepared by / date",
            "Reviewed by / date",
            "@media print",
        ):
            self.assertIn(needle, printed)
        self.assertNotIn("<bank>", printed)
        for banned in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(banned, printed)
        status, raw, _ = day.request("GET", f"/wages/{self.statement_id}/payouts.csv")
        self.assertEqual(status, 200)
        text = raw.decode("utf-8")
        rows = text.strip().splitlines()
        self.assertEqual(len(rows), 3)
        self.assertIn("'=Pay <A>", text)
        self.assertIn("cancelled: wrong <method>", text)
        self.assertIn("PAY-B,cash,EGP,1400.00,400.00,1000.00,28.57%,standing", text)

    def test_empty_named_and_unknown_404(self) -> None:
        day = self.day
        empty_id = self.store.create_wage_statement(
            "2027-01-04", "2027-01-10", "EGP", "2", created_by="QA lead"
        )
        status, printed = day.get(f"/wages/{empty_id}/payouts/print")
        self.assertEqual(status, 200)
        self.assertIn("No payout batches yet.", printed)
        self.assertIn("Batches 0", printed)
        status, raw, _ = day.request("GET", f"/wages/{empty_id}/payouts.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.decode("utf-8").strip().splitlines()), 1)
        status, _ = day.get("/wages/999999/payouts/print")
        self.assertEqual(status, 404)
        status, _, _ = day.request("GET", "/wages/999999/payouts.csv")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
