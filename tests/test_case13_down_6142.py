"""Case 13-down (sheet 6142), hand-calculated before running.

May: Sara 20 h x 50 = 1000.00, Omar 10 h x 40 = 400.00, total
1400.00, PAY-1 paid in full. Omar's hours were wrong: 10 -> 9 h
x 40 = 360.00, correct May total 1360.00, correction difference
-40.00, PAY-1 frozen at 1400.00 paid. June (next pay): Sara
1000.00, Omar 400.00, total 1400.00; its payout carries a dated
deduction line Omar -40.00 for the May overpayment, lines sum to
the batch total 1360.00, Omar net 360.00. Paid total is net:
0.00 before, 1000.00 after Sara, 1360.00 after Omar, remaining
0.00, 100.00%. July payout for Omar 400.00 carries no second
deduction. Cancelling June before paying and recreating deducts
-40.00 once again. The deduction line itself cannot be marked
paid.
"""

import re
import unittest
from typing import Any

from labelward.store_common import StoreError
from tests.http_helper import HttpDay


class Case13DownTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.sara, _ = self.store.add_labeler("Sara")
        self.omar, _ = self.store.add_labeler("Omar")

    def tearDown(self) -> None:
        self.day.close()

    def _statement(
        self, start: str, end: str, entries: list[tuple[dict[str, Any], str, str]]
    ) -> int:
        statement_id = self.store.create_wage_statement(
            start, end, "EGP", "2", created_by="QA lead"
        )
        for labeler, hours, rate in entries:
            self.store.add_wage_entry(
                statement_id, labeler["id"], hours, rate, recorded_by="QA lead"
            )
        return int(statement_id)

    def _pay(
        self, batch_id: int, name: str, amount: str, date: str, reference: str
    ) -> int:
        batch = self.store.get_payout_batch(batch_id)
        assert batch is not None
        line = next(
            x
            for x in batch["lines"]
            if x["labeler_name"] == name and x["amount"] == amount
        )
        self.store.mark_payout_paid(batch_id, line["id"], date, "QA lead", reference)
        return int(line["id"])

    def test_down_correction_deducted_from_next_payout(self) -> None:
        store = self.store
        may = self._statement(
            "2026-05-01",
            "2026-05-31",
            [(self.sara, "20", "50"), (self.omar, "10", "40")],
        )
        pay1 = store.create_payout_batch(may, "PAY-1", "bank", "QA lead")
        self._pay(pay1, "Sara", "1000.00", "2026-05-31", "TXN-1")
        self._pay(pay1, "Omar", "400.00", "2026-06-01", "TXN-2")

        statement = store.get_wage_statement(may)
        assert statement is not None
        omar_entry = next(
            e["id"] for e in statement["entries"] if e["labeler_name"] == "Omar"
        )
        store.correct_wage_entry(
            may,
            omar_entry,
            "9",
            "40",
            reason="hours were overstated",
            actor="QA lead",
        )
        statement = store.get_wage_statement(may)
        batch1 = store.get_payout_batch(pay1)
        assert statement is not None and batch1 is not None
        self.assertEqual(statement["total_pay"], "1360.00")
        self.assertEqual(statement["copied_total"], "1400.00")
        self.assertEqual(statement["correction_difference"], "-40.00")
        self.assertEqual(
            (batch1["total"], batch1["paid_total"], batch1["remaining"]),
            ("1400.00", "1400.00", "0.00"),
        )

        june = self._statement(
            "2026-06-01",
            "2026-06-30",
            [(self.sara, "20", "50"), (self.omar, "10", "40")],
        )
        pay_june = store.create_payout_batch(june, "PAY-JUNE", "bank", "QA lead")
        batch = store.get_payout_batch(pay_june)
        assert batch is not None
        lines = {(x["labeler_name"], x["amount"]) for x in batch["lines"]}
        self.assertEqual(
            lines,
            {("Sara", "1000.00"), ("Omar", "400.00"), ("Omar", "-40.00")},
        )
        deduction = next(x for x in batch["lines"] if x["amount"] == "-40.00")
        self.assertEqual(deduction["status"], "deducted")
        self.assertEqual(deduction["deduction_statement_id"], may)
        self.assertTrue(deduction["deduction_date"])
        self.assertEqual(
            (batch["total"], batch["paid_total"], batch["remaining"]),
            ("1360.00", "0.00", "1360.00"),
        )
        # Median over owed lines (1000, 400) and June difference 0:
        # the -40.00 settles May inside this batch, not outside it.
        self.assertEqual(batch["median_line_amount"], "700.00")
        self.assertEqual(batch["statement_difference"], "0.00")

        # June statement and payout screens name the dated deduction.
        for path in (
            f"/wages/{june}",
            f"/payout/{pay_june}",
            f"/payout/{pay_june}/print",
        ):
            status, page = self.day.get(path)
            page = re.sub(r"\s+", " ", page)
            self.assertEqual(status, 200, path)
            self.assertIn("-40.00", page, path)
            self.assertIn("overpaid", page, path)
            self.assertIn(deduction["deduction_date"], page, path)
        csv_text = store.payout_batch_csv(pay_june).decode()
        self.assertIn("-40.00", csv_text)
        self.assertIn("deducted", csv_text)

        with self.assertRaises(StoreError) as caught:
            store.mark_payout_paid(
                pay_june, deduction["id"], "2026-06-30", "QA lead", "TXN-X"
            )
        self.assertIn("deduction", str(caught.exception))

        # Cancel before paying: recreating deducts once, not twice.
        store.cancel_payout_batch(pay_june, reason="wrong reference", actor="QA lead")
        pay_june = store.create_payout_batch(june, "PAY-JUNE-2", "bank", "QA lead")
        batch = store.get_payout_batch(pay_june)
        assert batch is not None
        self.assertEqual(batch["total"], "1360.00")
        self.assertEqual([x["amount"] for x in batch["lines"]].count("-40.00"), 1)

        self._pay(pay_june, "Sara", "1000.00", "2026-06-30", "TXN-3")
        batch = store.get_payout_batch(pay_june)
        assert batch is not None
        self.assertEqual(
            (batch["paid_total"], batch["remaining"]), ("1000.00", "360.00")
        )
        self._pay(pay_june, "Omar", "400.00", "2026-06-30", "TXN-4")
        batch = store.get_payout_batch(pay_june)
        assert batch is not None
        self.assertEqual(
            (
                batch["total"],
                batch["paid_total"],
                batch["remaining"],
                batch["paid_percent"],
            ),
            ("1360.00", "1360.00", "0.00", "100.00"),
        )

        # PAY-1 and May still frozen after June settles it.
        batch1 = store.get_payout_batch(pay1)
        assert batch1 is not None
        self.assertEqual(
            (batch1["total"], batch1["paid_total"]), ("1400.00", "1400.00")
        )

        # July: no second deduction.
        july = self._statement("2026-07-01", "2026-07-31", [(self.omar, "10", "40")])
        pay_july = store.create_payout_batch(july, "PAY-JULY", "bank", "QA lead")
        batch = store.get_payout_batch(pay_july)
        assert batch is not None
        self.assertEqual(batch["total"], "400.00")
        self.assertEqual(
            {(x["labeler_name"], x["amount"]) for x in batch["lines"]},
            {("Omar", "400.00")},
        )

        # Corrected back up after the deduction settled: the 40.00
        # comes back as a dated credit line on the next payout.
        # August Omar 400.00 + credit 40.00 = 440.00.
        store.correct_wage_entry(
            may,
            omar_entry,
            "10",
            "40",
            reason="hours were right after all",
            actor="QA lead",
        )
        august = self._statement("2026-08-01", "2026-08-31", [(self.omar, "10", "40")])
        pay_august = store.create_payout_batch(august, "PAY-AUGUST", "bank", "QA lead")
        batch = store.get_payout_batch(pay_august)
        assert batch is not None
        self.assertEqual(batch["total"], "440.00")
        self.assertEqual(
            {(x["labeler_name"], x["amount"], x["status"]) for x in batch["lines"]},
            {("Omar", "400.00", "pending"), ("Omar", "40.00", "pending")},
        )

    def test_restore_does_not_deduct_twice(self) -> None:
        # June batch with -40.00 cancelled, July deducts it, then
        # restoring June must refuse naming the July batch: two
        # standing -40.00 lines would take the 40.00 twice.
        store = self.store
        may = self._statement(
            "2026-05-01",
            "2026-05-31",
            [(self.sara, "20", "50"), (self.omar, "10", "40")],
        )
        pay1 = store.create_payout_batch(may, "PAY-1", "bank", "QA lead")
        self._pay(pay1, "Sara", "1000.00", "2026-05-31", "TXN-1")
        self._pay(pay1, "Omar", "400.00", "2026-06-01", "TXN-2")
        statement = store.get_wage_statement(may)
        assert statement is not None
        omar_entry = next(
            e["id"] for e in statement["entries"] if e["labeler_name"] == "Omar"
        )
        store.correct_wage_entry(
            may, omar_entry, "9", "40", reason="overstated", actor="QA lead"
        )
        june = self._statement("2026-06-01", "2026-06-30", [(self.omar, "10", "40")])
        pay_june = store.create_payout_batch(june, "PAY-JUNE", "bank", "QA lead")
        store.cancel_payout_batch(pay_june, reason="hold", actor="QA lead")
        july = self._statement("2026-07-01", "2026-07-31", [(self.omar, "10", "40")])
        pay_july = store.create_payout_batch(july, "PAY-JULY", "bank", "QA lead")
        batch = store.get_payout_batch(pay_july)
        assert batch is not None
        self.assertEqual(batch["total"], "360.00")
        with self.assertRaises(StoreError) as caught:
            store.restore_payout_batch(pay_june, reason="undo hold", actor="QA lead")
        self.assertIn("twice", str(caught.exception))
        self.assertIn("PAY-JULY", str(caught.exception))
