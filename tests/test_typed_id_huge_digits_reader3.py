"""Hand expectation: leading zeros are padding, not size.

5000 zeros then 1 is the number 1, in Latin or Arabic-Indic
digits, so a typed id written that way reads as id 1. 5000
nines is a number with 5000 significant digits, too large for
a record id, and is refused by name without echoing all 5000
digits back. Ordinary spellings read exactly as before.
"""

import unittest

from labelward.store_common import StoreError, typed_id


class TypedIdHugeDigitsReader3Test(unittest.TestCase):
    def test_padded_id_reads_as_written_huge_refused_by_name(self) -> None:
        self.assertEqual(typed_id("0" * 5000 + "1", "task id"), 1)
        self.assertEqual(typed_id("٠" * 5000 + "١", "task id"), 1)
        self.assertEqual(typed_id(" 0007 ", "task id"), 7)
        with self.assertRaises(StoreError) as caught:
            typed_id("9" * 5000, "task id")
        message = str(caught.exception)
        self.assertIn("task id", message)
        self.assertIn("5000", message)
        self.assertLess(len(message), 200)


if __name__ == "__main__":
    unittest.main()
