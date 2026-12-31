"""A line that settles another month is never counted as pay for its own month.

Omar earns 10 h x 40 = 400.00 a month. May is paid at 400.00, then
corrected to 9 h = 360.00, so the June payout is 400.00 - 40.00. May is
put back to 10 h, so the August payout is 400.00 + 40.00 = 440.00. By
hand: September is a plain 400.00, June and August owe nothing more, and
an eleventh August hour pays 40.00.
"""

import unittest

from tests.http_helper import HttpDay


class PayoutCreditBackTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.omar, _ = self.store.add_labeler("Omar")
        self.may = self._month(5, ["400.00"])
        self._correct(self.may, "9")
        self.june = self._month(6, ["400.00", "-40.00"])
        self._correct(self.may, "10")
        self.august = self._month(8, ["400.00", "40.00"])

    def tearDown(self) -> None:
        self.day.close()

    def _correct(self, statement_id: int, hours: str) -> None:
        statement = self.store.get_wage_statement(statement_id)
        assert statement is not None
        self.store.correct_wage_entry(
            statement_id,
            statement["entries"][0]["id"],
            hours,
            "40",
            reason="hours counted again",
            actor="QA lead",
        )

    def _pay_batch(self, statement_id: int, reference: str) -> list[str]:
        """Create one batch, pay its lines and return their amounts."""
        batch_id = self.store.create_payout_batch(
            statement_id, reference, "bank", "QA lead"
        )
        batch = self.store.get_payout_batch(batch_id)
        assert batch is not None
        for line in batch["lines"]:
            if line["status"] == "pending":
                self.store.mark_payout_paid(
                    batch_id,
                    line["id"],
                    "2026-12-30",
                    "QA lead",
                    f"{reference}-{line['id']}",
                )
        return [line["amount"] for line in batch["lines"]]

    def _month(self, month: int, expected: list[str]) -> int:
        statement_id = self.store.create_wage_statement(
            f"2026-{month:02}-01",
            f"2026-{month:02}-28",
            "EGP",
            "2",
            created_by="QA lead",
        )
        self.store.add_wage_entry(
            statement_id, self.omar["id"], "10", "40", recorded_by="QA lead"
        )
        paid = self._pay_batch(statement_id, f"PAY-{month}")
        self.assertEqual(sorted(paid), sorted(expected))
        return int(statement_id)

    def test_the_next_month_is_plain_pay(self) -> None:
        self._month(9, ["400.00"])

    def test_months_that_settled_may_owe_nothing(self) -> None:
        for statement_id in (self.june, self.august):
            statement = self.store.get_wage_statement(statement_id)
            assert statement is not None
            self.assertEqual(statement["copied_total"], "400.00")
            self.assertEqual(statement["correction_difference"], "0.00")

    def test_one_more_august_hour_is_paid(self) -> None:
        self._correct(self.august, "11")
        self.assertEqual(self._pay_batch(self.august, "PAY-8-MORE"), ["40.00"])
