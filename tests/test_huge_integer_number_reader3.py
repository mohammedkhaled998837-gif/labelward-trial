"""A huge written integer is refused by name, never crashes import.

Hand expectation: 10**400 seconds / a 10**400 box width is past
every finite float the program stores, so the shared number rule
refuses it like 1e999 (which reads as inf); ordinary numbers
(5 seconds, a 10x10 box at 0,0) still read clean.
"""

import unittest

from labelward.import_common import _is_number, _validate_annotation, field_fault


class HugeIntegerNumberReader3Test(unittest.TestCase):
    def test_huge_integer_refused_by_shared_rule(self) -> None:
        huge = 10**400
        self.assertFalse(_is_number(huge))
        self.assertIsNotNone(field_fault(huge, "number", minimum=0))
        annotation, error = _validate_annotation(
            "record 1", "Mona", "cat", ["cat"], [0, 0, huge, 10], "pixels"
        )
        self.assertIsNone(annotation)
        self.assertIn("finite numbers", error or "")
        self.assertTrue(_is_number(5))
        self.assertIsNone(field_fault(5, "number", minimum=0))
        annotation, error = _validate_annotation(
            "record 1", "Mona", "cat", ["cat"], [0, 0, 10, 10], "pixels"
        )
        self.assertIsNone(error)
        self.assertIsNotNone(annotation)


if __name__ == "__main__":
    unittest.main()
