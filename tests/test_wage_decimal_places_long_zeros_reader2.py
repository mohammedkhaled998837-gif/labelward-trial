"""Decimal places typed with many leading zeros read as the number.

Expected figure: "0" * 5000 + "2" is the whole number 2, inside the
declared 0..10 range, so the statement is created with 2 places.
Before the fix int() on the 5001-digit text raised ValueError
(Python's integer string conversion limit) and crashed the press
instead of reading the number the lead typed.
"""

import unittest

from tests.http_helper import HttpDay


class WageDecimalPlacesLongZerosTest(unittest.TestCase):
    def test_long_leading_zeros_read_as_two_places(self) -> None:
        day = HttpDay()
        try:
            statement_id = day.store.create_wage_statement(
                "2027-02-01",
                "2027-02-28",
                "EGP",
                "0" * 5000 + "2",
                created_by="QA lead",
            )
            statement = day.store.get_wage_statement(statement_id)
            assert statement is not None
            self.assertEqual(statement["decimal_places"], 2)
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
