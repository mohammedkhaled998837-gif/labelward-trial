"""Paid money follows the person on the statement, not the entry id.

Hand-calculated first. Mona 7.5 h x 20 = 150.00 and Sara 5 h x 20
= 100.00 are both paid. Mona's entry is cancelled and written
again as 8 h x 20 = 160.00 under a new entry id: the new payout
owes Mona 160.00 - 150.00 already paid = 10.00 only, and Sara,
unchanged, is owed 0.00; the batch total is 10.00. Written again
as 7 h x 20 = 140.00 instead, Mona was overpaid 150.00 - 140.00
= 10.00, so no payout is created and the refusal names the
10.00 excess; Sara is not affected either way. Correcting Mona's
name to Mona Adel between payment and rewriting changes nothing:
the paid 150.00 still credits her, so she is still owed 10.00.
"""

import unittest

from labelward.store_common import StoreError
from tests.http_helper import HttpDay


class PayoutRewrittenEntryPersonTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.ids = {}
        for name in ("Mona", "Sara"):
            row, _ = self.store.add_labeler(name)
            self.ids[name] = row["id"]

    def tearDown(self) -> None:
        self.day.close()

    def _paid_statement(self) -> tuple[int, int]:
        store = self.store
        sid = store.create_wage_statement(
            "2026-05-01", "2026-05-31", "EGP", "2", created_by="lead"
        )
        mona_entry = store.add_wage_entry(
            sid, self.ids["Mona"], "7.5", "20", recorded_by="lead"
        )
        store.add_wage_entry(sid, self.ids["Sara"], "5", "20", recorded_by="lead")
        batch = store.create_payout_batch(sid, "MAY", "bank", "lead")
        got = store.get_payout_batch(batch)
        assert got is not None
        self.assertEqual(got["total"], "250.00")
        for line in got["lines"]:
            store.mark_payout_paid(
                batch, line["id"], "2026-06-01", "lead", f"TX-{line['id']}"
            )
        store.cancel_wage_entry(
            sid, mona_entry, reason="hours entered wrong", actor="lead"
        )
        return sid, mona_entry

    def test_rewritten_entry_pays_only_the_difference(self) -> None:
        store = self.store
        sid, old_entry = self._paid_statement()
        new_entry = store.add_wage_entry(
            sid, self.ids["Mona"], "8", "20", recorded_by="lead"
        )
        self.assertNotEqual(new_entry, old_entry)
        statement = store.get_wage_statement(sid)
        assert statement is not None
        self.assertEqual(statement["total_pay"], "260.00")
        self.assertEqual(statement["correction_difference"], "10.00")
        supplement = store.create_payout_batch(sid, "MAY-SUP", "bank", "lead")
        got = store.get_payout_batch(supplement)
        assert got is not None
        self.assertEqual(
            {line["labeler_name"]: line["amount"] for line in got["lines"]},
            {"Mona": "10.00", "Sara": "0.00"},
        )
        self.assertEqual(got["total"], "10.00")

    def test_renamed_then_rewritten_still_pays_only_the_difference(self) -> None:
        store = self.store
        sid, old_entry = self._paid_statement()
        store.rename_labeler(self.ids["Mona"], "Mona Adel")
        new_entry = store.add_wage_entry(
            sid, self.ids["Mona"], "8", "20", recorded_by="lead"
        )
        self.assertNotEqual(new_entry, old_entry)
        supplement = store.create_payout_batch(sid, "MAY-SUP", "bank", "lead")
        got = store.get_payout_batch(supplement)
        assert got is not None
        self.assertEqual(
            {line["labeler_name"]: line["amount"] for line in got["lines"]},
            {"Mona Adel": "10.00", "Sara": "0.00"},
        )
        self.assertEqual(got["total"], "10.00")

    def test_legacy_line_renamed_then_rewritten_pays_difference(self) -> None:
        store = self.store
        sid, old_entry = self._paid_statement()
        # A payout line copied before the entry link existed.
        store.db.execute(
            "UPDATE payout_lines SET entry_id = NULL WHERE labeler_name = 'Mona'"
        )
        store.db.commit()
        store.rename_labeler(self.ids["Mona"], "Mona Adel")
        new_entry = store.add_wage_entry(
            sid, self.ids["Mona"], "8", "20", recorded_by="lead"
        )
        self.assertNotEqual(new_entry, old_entry)
        supplement = store.create_payout_batch(sid, "MAY-SUP", "bank", "lead")
        got = store.get_payout_batch(supplement)
        assert got is not None
        self.assertEqual(
            {line["labeler_name"]: line["amount"] for line in got["lines"]},
            {"Mona Adel": "10.00", "Sara": "0.00"},
        )
        self.assertEqual(got["total"], "10.00")

    def test_rewritten_below_paid_refuses_naming_the_excess(self) -> None:
        store = self.store
        sid, old_entry = self._paid_statement()
        new_entry = store.add_wage_entry(
            sid, self.ids["Mona"], "7", "20", recorded_by="lead"
        )
        self.assertNotEqual(new_entry, old_entry)
        statement = store.get_wage_statement(sid)
        assert statement is not None
        self.assertEqual(statement["total_pay"], "240.00")
        self.assertEqual(statement["correction_difference"], "-10.00")
        with self.assertRaises(StoreError) as caught:
            store.create_payout_batch(sid, "MAY-SUP", "bank", "lead")
        message = str(caught.exception)
        self.assertIn("10.00", message)
        self.assertIn("overpaid", message)
        self.assertEqual(len(store.list_payout_batches(sid)), 1)


if __name__ == "__main__":
    unittest.main()
