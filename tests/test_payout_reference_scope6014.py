"""One bank transfer pays many lines; a returned reference never pays again.

Hand-calculated first: Sara 20 h x 50 = 1000.00, Omar 10 h x 40 =
400.00, Mona 10 h x 30 = 300.00; batch total 1700.00 EGP. One bank
transfer TX-1 on 2026-12-28 pays all three lines of the batch:
paid 1700.00, remaining 0.00, 100.00%. The same reference on a
different paid date in the same batch is refused, and in another
batch is refused. Omar's line returns on 2026-12-30 (wrong account):
paid 1300.00, remaining 400.00, and TX-1 settles no line after that.
Omar is paid again with TX-2 on 2026-12-31 and returns a second time
on 2027-01-02 (closed account): the first return (2026-12-30, TX-1,
originally paid 2026-12-28, wrong account) stays readable in the
record, on the screen and print sheet, and in the CSV, beside the
second return; neither TX-1 nor TX-2 settles a line again. Omar is
finally paid with TX-3 on 2027-01-03: paid 1700.00 again.
"""

import unittest

from labelward.store_common import StoreError
from tests.http_helper import HttpDay


class PayoutReferenceScopeTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.ids = {}
        for name in ("Sara", "Omar", "Mona"):
            row, _ = self.store.add_labeler(name)
            self.ids[name] = row["id"]
        self.statement_id = self.store.create_wage_statement(
            "2026-12-21", "2026-12-27", "EGP", "2", created_by="QA lead"
        )
        for name, hours, rate in (
            ("Sara", "20", "50"),
            ("Omar", "10", "40"),
            ("Mona", "10", "30"),
        ):
            self.store.add_wage_entry(
                self.statement_id,
                self.ids[name],
                hours,
                rate,
                recorded_by="QA lead",
            )

    def tearDown(self) -> None:
        self.day.close()

    def test_one_transfer_many_lines_returned_reference_dead(self) -> None:
        store, day = self.store, self.day
        batch_id = store.create_payout_batch(
            self.statement_id, "PAY-6014", "bank transfer", "QA lead"
        )
        batch = store.get_payout_batch(batch_id)
        assert batch is not None
        self.assertEqual(batch["total"], "1700.00")
        lines = {line["labeler_name"]: line["id"] for line in batch["lines"]}

        store.mark_payout_paid(batch_id, lines["Sara"], "2026-12-28", "QA lead", "TX-1")
        # Same batch, same reference, different paid date: refused.
        with self.assertRaises(StoreError) as caught:
            store.mark_payout_paid(
                batch_id, lines["Omar"], "2026-12-29", "QA lead", "TX-1"
            )
        self.assertIn("TX-1", str(caught.exception))
        # Same batch, same reference, same paid date: one transfer.
        store.mark_payout_paid(batch_id, lines["Omar"], "2026-12-28", "QA lead", "TX-1")
        store.mark_payout_paid(batch_id, lines["Mona"], "2026-12-28", "QA lead", "TX-1")
        batch = store.get_payout_batch(batch_id)
        assert batch is not None
        self.assertEqual(
            (batch["paid_total"], batch["remaining"], batch["paid_percent"]),
            ("1700.00", "0.00", "100.00"),
        )

        store.mark_payout_pending(
            batch_id,
            lines["Omar"],
            reason="wrong account",
            actor="QA lead",
            returned_on="2026-12-30",
        )
        batch = store.get_payout_batch(batch_id)
        assert batch is not None
        self.assertEqual(
            (batch["paid_total"], batch["remaining"]), ("1300.00", "400.00")
        )
        # A returned reference settles no line after the return.
        with self.assertRaises(StoreError) as caught:
            store.mark_payout_paid(
                batch_id, lines["Omar"], "2026-12-28", "QA lead", "TX-1"
            )
        self.assertIn("TX-1", str(caught.exception))

        store.mark_payout_paid(batch_id, lines["Omar"], "2026-12-31", "QA lead", "TX-2")
        store.mark_payout_pending(
            batch_id,
            lines["Omar"],
            reason="closed account",
            actor="QA lead",
            returned_on="2027-01-02",
        )
        batch = store.get_payout_batch(batch_id)
        assert batch is not None
        omar = next(line for line in batch["lines"] if line["labeler_name"] == "Omar")
        # The second return does not erase the first.
        self.assertEqual(omar["first_returned_on"], "2026-12-30")
        self.assertEqual(omar["first_returned_payment_reference"], "TX-1")
        self.assertEqual(omar["first_returned_paid_on"], "2026-12-28")
        self.assertEqual(omar["first_return_reason"], "wrong account")
        self.assertEqual(omar["returned_on"], "2027-01-02")
        self.assertEqual(omar["returned_payment_reference"], "TX-2")
        self.assertEqual(omar["returned_paid_on"], "2026-12-31")
        self.assertEqual(omar["return_reason"], "closed account")
        for dead in ("TX-1", "TX-2"):
            with self.assertRaises(StoreError):
                store.mark_payout_paid(
                    batch_id, lines["Omar"], "2027-01-03", "QA lead", dead
                )

        status, page = day.get(f"/payout/{batch_id}")
        self.assertEqual(status, 200)
        self.assertIn("first returned 2026-12-30", page)
        self.assertIn("TX-1", page)
        self.assertIn("wrong account", page)
        status, printed = day.get(f"/payout/{batch_id}/print")
        self.assertEqual(status, 200)
        self.assertIn("first returned 2026-12-30", printed)
        status, raw, _ = day.request("GET", f"/payout/{batch_id}.csv")
        self.assertEqual(status, 200)
        text = raw.decode("utf-8")
        self.assertIn("First return,Omar,2026-12-30,TX-1,2026-12-28", text)
        self.assertIn("wrong account", text)

        store.mark_payout_paid(batch_id, lines["Omar"], "2027-01-03", "QA lead", "TX-3")
        batch = store.get_payout_batch(batch_id)
        assert batch is not None
        self.assertEqual(
            (batch["paid_total"], batch["remaining"], batch["paid_percent"]),
            ("1700.00", "0.00", "100.00"),
        )

        # The same reference in another batch is refused, same date or not.
        other_statement = store.create_wage_statement(
            "2026-12-21", "2026-12-27", "EGP", "2", created_by="QA lead"
        )
        store.add_wage_entry(
            other_statement,
            self.ids["Sara"],
            "1",
            "50",
            recorded_by="QA lead",
            confirm_duplicate_period=True,
            duplicate_period_reason="second statement in the same period",
        )
        other_batch = store.create_payout_batch(
            other_statement, "PAY-6014-B", "bank transfer", "QA lead"
        )
        other = store.get_payout_batch(other_batch)
        assert other is not None
        with self.assertRaises(StoreError) as caught:
            store.mark_payout_paid(
                other_batch, other["lines"][0]["id"], "2027-01-03", "QA lead", "TX-3"
            )
        self.assertIn("TX-3", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
