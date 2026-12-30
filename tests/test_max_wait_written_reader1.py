"""A maximum wait written with thousands of digits is refused by
name, not a crash; padding zeros and Arabic-Indic digits still read.
"""

import unittest

from labelward.adjudication_aging import checked_max_wait
from labelward.store_common import StoreError


class MaxWaitWrittenReader1Test(unittest.TestCase):
    def test_huge_written_max_wait_refused_by_name(self) -> None:
        # Hand check: 5000 nines is no whole number of days a lead
        # can mean; the page must refuse it by name (StoreError),
        # never crash converting it.
        with self.assertRaises(StoreError) as caught:
            checked_max_wait("9" * 5000)
        self.assertIn("maximum wait", str(caught.exception))
        # Padding is not size: 5000 zeros before 7 is still 7 days,
        # and Arabic-Indic digits read as before.
        self.assertEqual(checked_max_wait("0" * 5000 + "7"), 7)
        self.assertEqual(checked_max_wait("٠٠٧"), 7)


if __name__ == "__main__":
    unittest.main()
