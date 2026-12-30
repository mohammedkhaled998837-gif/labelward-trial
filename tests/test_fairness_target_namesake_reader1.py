"""Fairness targets keep case-distinct labelers apart.

Hand expectation: the roster holds two different labelers, "Mona"
and "MONA" (labeler names are unique as written). Targets
Mona=50 and MONA=50 name each of them once, so they read back as
{"Mona": 50, "MONA": 50}; a lone Mona=100 belongs to Mona, not to
MONA. A typed "mona" matches neither as written and both when
case is folded, so it is refused by name instead of being given
to either person.
"""

import unittest
from decimal import Decimal

from labelward.assignment_fairness import parse_fairness_targets
from labelward.store_common import StoreError


class FairnessTargetNamesakeTest(unittest.TestCase):
    def test_case_distinct_labelers_keep_their_own_targets(self) -> None:
        roster = ["Mona", "MONA"]
        self.assertEqual(
            parse_fairness_targets("Mona=50\nMONA=50", roster),
            {"Mona": Decimal("50"), "MONA": Decimal("50")},
        )
        self.assertEqual(
            parse_fairness_targets("Mona=100", roster),
            {"Mona": Decimal("100")},
        )
        with self.assertRaises(StoreError):
            parse_fairness_targets("mona=100", roster)


if __name__ == "__main__":
    unittest.main()
