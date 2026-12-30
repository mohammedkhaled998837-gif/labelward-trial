"""Money refusal branches that guard against paying twice.

Worked example first: Sara 10 h x 100 = 1000.00 and Omar 5 h x 80 =
400.00, statement total 1400.00 EGP. Cancelling Sara leaves 400.00.
A new Sara entry 2 h x 100 = 200.00 makes 600.00; restoring the old
Sara entry then must be refused by name (she already has an active
entry), and the total stays 600.00, never 1600.00. Cancelling the new
entry and restoring the old one returns the total to 1400.00.

Payout batch PAY-1 totals 1400.00; paying Sara leaves paid 1000.00
and remaining 400.00. After marking her pending again and cancelling
PAY-1, a new batch PAY-2 stands at 1400.00; restoring PAY-1 must be
refused naming PAY-2, so only one standing batch can pay the 1400.00.

Every other refusal below (non-positive hours, blank actor or reason,
unknown statement/entry/batch/line, work on a cancelled statement or
entry, restoring what is not cancelled, cancelling twice) must leave
the statement total at 1400.00 and store nothing.
"""

import unittest
from typing import cast

from labelward.store_common import StoreError
from tests.http_helper import HttpDay


class MoneyRefusals4478Test(unittest.TestCase):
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
        self.sara_entry = self.store.add_wage_entry(
            self.statement_id, self.ids["Sara"], "10", "100", recorded_by="QA lead"
        )
        self.store.add_wage_entry(
            self.statement_id, self.ids["Omar"], "5", "80", recorded_by="QA lead"
        )

    def tearDown(self) -> None:
        self.day.close()

    def total(self) -> str:
        statement = self.store.get_wage_statement(self.statement_id)
        assert statement is not None
        return cast(str, statement["total_pay"])

    def refused(self, fragment: str, call: object) -> None:
        with self.assertRaises(StoreError) as caught:
            call()  # type: ignore[operator]
        self.assertIn(fragment, str(caught.exception))

    def test_restore_entry_clash_never_double_counts(self) -> None:
        store = self.store
        self.assertEqual(self.total(), "1400.00")
        store.cancel_wage_entry(
            self.statement_id, self.sara_entry, reason="wrong hours", actor="QA lead"
        )
        self.assertEqual(self.total(), "400.00")
        # A cancelled entry cannot be corrected or cancelled again.
        self.refused(
            "cancelled; restore it before correcting",
            lambda: store.correct_wage_entry(
                self.statement_id,
                self.sara_entry,
                "11",
                "100",
                reason="fix",
                actor="QA lead",
            ),
        )
        self.refused(
            "already cancelled",
            lambda: store.cancel_wage_entry(
                self.statement_id, self.sara_entry, reason="again", actor="QA lead"
            ),
        )
        self.refused(
            "a reason is required to restore an entry",
            lambda: store.restore_wage_entry(
                self.statement_id, self.sara_entry, reason=" ", actor="QA lead"
            ),
        )
        new_entry = store.add_wage_entry(
            self.statement_id, self.ids["Sara"], "2", "100", recorded_by="QA lead"
        )
        self.assertEqual(self.total(), "600.00")
        self.refused(
            "already has an active entry",
            lambda: store.restore_wage_entry(
                self.statement_id, self.sara_entry, reason="undo", actor="QA lead"
            ),
        )
        self.assertEqual(self.total(), "600.00")
        store.cancel_wage_entry(
            self.statement_id, new_entry, reason="wrong entry", actor="QA lead"
        )
        store.restore_wage_entry(
            self.statement_id, self.sara_entry, reason="undo", actor="QA lead"
        )
        self.assertEqual(self.total(), "1400.00")
        self.refused(
            "not cancelled",
            lambda: store.restore_wage_entry(
                self.statement_id, self.sara_entry, reason="undo", actor="QA lead"
            ),
        )

    def test_restore_payout_while_standing_batch_refused(self) -> None:
        store = self.store
        first = store.create_payout_batch(
            self.statement_id, "PAY-1", "bank transfer", "QA lead"
        )
        batch = store.get_payout_batch(first)
        assert batch is not None
        self.assertEqual(batch["total"], "1400.00")
        lines = {line["labeler_name"]: line["id"] for line in batch["lines"]}
        store.mark_payout_paid(first, lines["Sara"], "2026-12-28", "QA lead", "TXN-1")
        batch = store.get_payout_batch(first)
        assert batch is not None
        self.assertEqual(
            (batch["paid_total"], batch["remaining"]), ("1000.00", "400.00")
        )
        # Omar is not paid, so he cannot be marked pending again.
        self.refused(
            "is not marked paid",
            lambda: store.mark_payout_pending(
                first, lines["Omar"], reason="undo", actor="QA lead"
            ),
        )
        self.refused(
            "is not in batch",
            lambda: store.mark_payout_paid(
                first, 999999, "2026-12-28", "QA lead", "TXN-X"
            ),
        )
        store.mark_payout_pending(
            first, lines["Sara"], reason="wrong account", actor="QA lead"
        )
        store.cancel_payout_batch(first, reason="wrong batch", actor="QA lead")
        self.refused(
            "already cancelled",
            lambda: store.cancel_payout_batch(first, reason="again", actor="QA lead"),
        )
        second = store.create_payout_batch(
            self.statement_id, "PAY-2", "bank transfer", "QA lead"
        )
        self.refused(
            "already has a standing payout batch",
            lambda: store.restore_payout_batch(first, reason="undo", actor="QA lead"),
        )
        standing = [
            b
            for b in store.list_payout_batches(self.statement_id)
            if not b["cancelled_at"]
        ]
        self.assertEqual([b["reference"] for b in standing], ["PAY-2"])
        self.assertEqual(standing[0]["total"], "1400.00")
        self.refused(
            "is not cancelled",
            lambda: store.restore_payout_batch(second, reason="undo", actor="QA lead"),
        )
        self.refused(
            "does not exist",
            lambda: store.cancel_payout_batch(999999, reason="ghost", actor="QA lead"),
        )
        self.refused(
            "does not exist",
            lambda: store.restore_payout_batch(999999, reason="ghost", actor="QA lead"),
        )

    def test_bad_money_inputs_store_nothing(self) -> None:
        store = self.store
        for hours, fragment in (
            ("0", "hours must be more than zero"),
            ("-1", "hours must be a plain number"),
        ):
            self.refused(
                fragment,
                lambda hours=hours: store.add_wage_entry(
                    self.statement_id,
                    self.ids["Omar"],
                    hours,
                    "80",
                    recorded_by="QA lead",
                ),
            )
        self.refused(
            "does not exist",
            lambda: store.add_wage_entry(
                self.statement_id, 999999, "1", "80", recorded_by="QA lead"
            ),
        )
        self.refused(
            "does not exist",
            lambda: store.add_wage_entry(
                999999, self.ids["Sara"], "1", "80", recorded_by="QA lead"
            ),
        )
        self.refused(
            "is not in statement",
            lambda: store.correct_wage_entry(
                self.statement_id,
                999999,
                "1",
                "80",
                reason="fix",
                actor="QA lead",
            ),
        )
        self.refused(
            "hours must be more than zero",
            lambda: store.correct_wage_entry(
                self.statement_id,
                self.sara_entry,
                "0",
                "100",
                reason="fix",
                actor="QA lead",
            ),
        )
        self.refused(
            "a reason is required to correct",
            lambda: store.correct_wage_entry(
                self.statement_id,
                self.sara_entry,
                "11",
                "100",
                reason="",
                actor="QA lead",
            ),
        )
        self.refused(
            "period start is required",
            lambda: store.create_wage_statement(
                "", "2026-12-27", "EGP", "2", created_by="QA lead"
            ),
        )
        self.refused(
            "period end is required",
            lambda: store.create_wage_statement(
                "2026-12-21", "", "EGP", "2", created_by="QA lead"
            ),
        )
        self.refused(
            "who recorded the hours is required",
            lambda: store.add_wage_entry(
                self.statement_id, self.ids["Sara"], "1", "100", recorded_by=" "
            ),
        )
        self.refused(
            "a reason is required to cancel an entry",
            lambda: store.cancel_wage_entry(
                self.statement_id, self.sara_entry, reason="", actor="QA lead"
            ),
        )
        self.refused(
            "does not exist",
            lambda: store.create_payout_batch(
                999999, "PAY-X", "bank transfer", "QA lead"
            ),
        )
        self.assertIsNone(store.get_payout_batch(999999))
        self.refused("does not exist", lambda: store.payout_batch_csv(999999))
        self.refused(
            "does not exist",
            lambda: store.mark_payout_paid(999999, 1, "2026-12-28", "QA lead", "TXN-X"),
        )
        self.assertEqual(self.total(), "1400.00")

    def test_cancelled_statement_refuses_entries_and_payout(self) -> None:
        store = self.store
        self.refused(
            "is not cancelled",
            lambda: store.restore_wage_statement(
                self.statement_id, reason="undo", actor="QA lead"
            ),
        )
        self.refused(
            "a reason is required to cancel a statement",
            lambda: store.cancel_wage_statement(
                self.statement_id, reason="", actor="QA lead"
            ),
        )
        store.cancel_wage_statement(
            self.statement_id, reason="duplicate period", actor="QA lead"
        )
        self.refused(
            "already cancelled",
            lambda: store.cancel_wage_statement(
                self.statement_id, reason="again", actor="QA lead"
            ),
        )
        self.refused(
            "is cancelled; restore it before adding entries",
            lambda: store.add_wage_entry(
                self.statement_id,
                self.ids["Sara"],
                "1",
                "100",
                recorded_by="QA lead",
            ),
        )
        self.refused(
            "is cancelled",
            lambda: store.create_payout_batch(
                self.statement_id, "PAY-X", "bank transfer", "QA lead"
            ),
        )
        self.refused(
            "a reason is required to restore a statement",
            lambda: store.restore_wage_statement(
                self.statement_id, reason="", actor="QA lead"
            ),
        )
        store.restore_wage_statement(
            self.statement_id, reason="not a duplicate", actor="QA lead"
        )
        self.assertEqual(self.total(), "1400.00")
        status, page = self.day.get(f"/wages/{self.statement_id}")
        self.assertEqual(status, 200)
        self.assertIn("1400.00", page)


if __name__ == "__main__":
    unittest.main()
