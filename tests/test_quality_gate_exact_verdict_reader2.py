"""Quality gate verdict compares the exact percent, not the rounded one.

Worked examples:
- 2/3 = 66.666... percent, which is below a 66.67 threshold, so
  the verdict is fail even though the observed percent printed to
  two places is 66.67.
- 2/3 = 66.666... is above a 66.66 threshold: pass.
- 6667/10000 = 66.67 exactly, at the 66.67 threshold: pass.
- 1/2 = 50 exactly, at the 50 threshold: pass.
- 0 denominator stays undefined, never a pass.
"""

import unittest
from decimal import Decimal

from labelward.quality_gate import gate_verdict


class QualityGateExactVerdictReader2Test(unittest.TestCase):
    def test_below_threshold_fails_even_when_rounded_up_to_it(self) -> None:
        observed, verdict = gate_verdict(2, 3, Decimal("66.67"))
        self.assertEqual(observed, Decimal("66.67"))
        self.assertEqual(verdict, "fail")

    def test_above_and_at_threshold_pass(self) -> None:
        self.assertEqual(gate_verdict(2, 3, Decimal("66.66"))[1], "pass")
        self.assertEqual(gate_verdict(6667, 10000, Decimal("66.67"))[1], "pass")
        self.assertEqual(gate_verdict(1, 2, Decimal("50"))[1], "pass")

    def test_zero_denominator_undefined(self) -> None:
        self.assertEqual(gate_verdict(0, 0, Decimal("50")), (None, "undefined"))


if __name__ == "__main__":
    unittest.main()
