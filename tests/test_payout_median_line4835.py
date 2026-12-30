"""Median payout line amount beside total, paid and remaining.

Hand-calculated first: Sara 20 h x 50 = 1000.00, Omar 10 h x 40 =
400.00, Mona 5 h x 0 = 0.00; ordered 0.00 / 400.00 / 1000.00, so
the median line amount is 400.00 EGP beside the total 1400.00, on
the screen, the printable sheet and the CSV. Paying Sara does not
move it: paid and pending lines both stand in the batch. A second
batch with Layla 1 h x 10.01 = 10.01 and Karim 1 h x 20.02 = 20.02
has the even-count median (10.01 + 20.02) / 2 = 15.015 exactly,
beside its total 30.03. A single 0.00 line has a true median of
0.00, never undefined.
"""

import unittest

from tests.http_helper import HttpDay


class PayoutMedianLineTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.ids = {}
        for name in ("Sara", "Omar", "Mona", "Layla", "Karim"):
            row, _ = self.store.add_labeler(name)
            self.ids[name] = row["id"]

    def tearDown(self) -> None:
        self.day.close()

    def _batch(self, reference: str, entries: tuple[tuple[str, str, str], ...]) -> int:
        statement_id = self.store.create_wage_statement(
            "2026-12-21", "2026-12-27", "EGP", "2", created_by="QA lead"
        )
        for name, hours, rate in entries:
            self.store.add_wage_entry(
                statement_id,
                self.ids[name],
                hours,
                rate,
                recorded_by="QA lead",
            )
        return int(
            self.store.create_payout_batch(
                statement_id, reference, "bank transfer", "QA lead"
            )
        )

    def test_median_line_amount_screen_print_csv(self) -> None:
        store, day = self.store, self.day
        batch_id = self._batch(
            "PAY-4835",
            (("Sara", "20", "50"), ("Omar", "10", "40"), ("Mona", "5", "0")),
        )
        batch = store.get_payout_batch(batch_id)
        assert batch is not None
        self.assertEqual(batch["total"], "1400.00")
        self.assertEqual(batch["median_line_amount"], "400.00")

        status, page = day.get(f"/payout/{batch_id}")
        self.assertEqual(status, 200)
        self.assertIn("median line amount 400.00 EGP", page)
        status, printed = day.get(f"/payout/{batch_id}/print")
        self.assertEqual(status, 200)
        self.assertIn(
            "<tr><td>Median line amount</td><td>400.00 EGP</td></tr>",
            printed,
        )
        status, raw, _ = day.request("GET", f"/payout/{batch_id}.csv")
        self.assertEqual(status, 200)
        self.assertIn("Median line amount,400.00,EGP", raw.decode("utf-8"))

        lines = {line["labeler_name"]: line["id"] for line in batch["lines"]}
        store.mark_payout_paid(
            batch_id, lines["Sara"], "2026-12-28", "QA lead", "TXN-4835"
        )
        batch = store.get_payout_batch(batch_id)
        assert batch is not None
        self.assertEqual(batch["median_line_amount"], "400.00")

    def test_even_count_exact_half_and_true_zero(self) -> None:
        store = self.store
        even_id = self._batch(
            "PAY-4835-even",
            (("Layla", "1", "10.01"), ("Karim", "1", "20.02")),
        )
        batch = store.get_payout_batch(even_id)
        assert batch is not None
        self.assertEqual(batch["total"], "30.03")
        self.assertEqual(batch["median_line_amount"], "15.015")

        zero_id = self._batch("PAY-4835-zero", (("Mona", "5", "0"),))
        batch = store.get_payout_batch(zero_id)
        assert batch is not None
        self.assertEqual(batch["median_line_amount"], "0.00")


if __name__ == "__main__":
    unittest.main()
