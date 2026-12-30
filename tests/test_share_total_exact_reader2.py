"""Expected figures first, by hand.

50.000000000000000000000000001 + 25 + 25 = 100.000000000000000000000000001,
not 100, so both share readers must refuse it by name. The same
shares without the trailing 1 add to exactly 100 and must pass.
"""

import unittest

from labelward.assignment_fairness import parse_fairness_targets
from labelward.dataset_split import parse_shares
from labelward.store_common import StoreError

OVER = "50.000000000000000000000000001"


class ShareTotalExactTest(unittest.TestCase):
    def test_split_shares_over_100_refused(self) -> None:
        with self.assertRaises(StoreError) as caught:
            parse_shares(OVER, "25", "25")
        self.assertIn("100.000000000000000000000000001", str(caught.exception))

    def test_fairness_targets_over_100_refused(self) -> None:
        text = f"Mona={OVER}\nKarim=25\nSara=25"
        with self.assertRaises(StoreError) as caught:
            parse_fairness_targets(text, ["Mona", "Karim", "Sara"])
        self.assertIn("100.000000000000000000000000001", str(caught.exception))

    def test_exact_100_still_passes(self) -> None:
        self.assertEqual(parse_shares("50", "25", "25")[0], 50)
        targets = parse_fairness_targets(
            "Mona=50\nKarim=25\nSara=25", ["Mona", "Karim", "Sara"]
        )
        self.assertEqual(targets["Mona"], 50)


if __name__ == "__main__":
    unittest.main()
