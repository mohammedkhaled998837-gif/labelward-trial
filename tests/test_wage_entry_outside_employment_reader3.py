"""Reader 3: wage hours for a period outside the employment.

Hand expectation: Sara left 2026-12-15. A January 2027 statement
entry for her (10 h x 50 = 500) is refused naming her and the
left date, and nothing is saved; the December statement, the
month she left mid-period, still records her 10 h x 50 = 500.00
exactly. Mona joined 2027-02-01, so a January 2027 entry for
her is refused naming the joined date. Omar, employed through
January, records 8 h x 50 = 400.00, so the January total is
exactly 400.00.
"""

import unittest

from labelward.store import Store, StoreError


class WageEntryOutsideEmploymentReader3Test(unittest.TestCase):
    def test_period_outside_employment_refused(self) -> None:
        store = Store(":memory:")
        try:
            sara, _ = store.add_labeler("Sara", "2026-01-05")
            store.mark_labeler_left(sara["id"], "moved away", "QA lead", "2026-12-15")
            mona, _ = store.add_labeler("Mona", "2027-02-01")
            omar, _ = store.add_labeler("Omar", "2026-01-05")
            january = store.create_wage_statement(
                "2027-01-01", "2027-01-31", "EGP", "2", created_by="QA lead"
            )
            with self.assertRaises(StoreError) as caught:
                store.add_wage_entry(
                    january, sara["id"], "10", "50", recorded_by="QA lead"
                )
            self.assertIn("Sara", str(caught.exception))
            self.assertIn("2026-12-15", str(caught.exception))
            with self.assertRaises(StoreError) as caught:
                store.add_wage_entry(
                    january, mona["id"], "10", "50", recorded_by="QA lead"
                )
            self.assertIn("2027-02-01", str(caught.exception))
            store.add_wage_entry(january, omar["id"], "8", "50", recorded_by="QA lead")
            statement = store.get_wage_statement(january)
            self.assertIsNotNone(statement)
            assert statement is not None
            self.assertEqual(statement["total_pay"], "400.00")
            december = store.create_wage_statement(
                "2026-12-01", "2026-12-31", "EGP", "2", created_by="QA lead"
            )
            store.add_wage_entry(
                december, sara["id"], "10", "50", recorded_by="QA lead"
            )
            statement = store.get_wage_statement(december)
            self.assertIsNotNone(statement)
            assert statement is not None
            self.assertEqual(statement["total_pay"], "500.00")
        finally:
            store.close()
