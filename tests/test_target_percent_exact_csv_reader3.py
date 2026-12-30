"""Typed target percents reach CSV exactly as typed.

Hand calculation: 0.1234567 + 99.8765433 = 100 exactly, so both
target lines are accepted. The screen shows each target as typed;
the CSV target_percent column must carry the same digits, not a
four-decimal rounding (0.1235 / 99.8765). A target typed with
trailing zeros, 50.00 + 50.00 = 100, still exports as 50.
"""

import csv
import io
import unittest

from labelward.assignment_fairness import (
    fairness_csv,
    fairness_report,
    parse_fairness_targets,
)
from labelward.balance import balance_csv, balance_report, parse_targets


def _targets(text: str) -> dict[str, str]:
    rows = list(csv.DictReader(io.StringIO(text)))
    key = "label" if "label" in rows[0] else "labeler"
    return {row[key]: row["target_percent"] for row in rows}


class TargetPercentExactCsvTest(unittest.TestCase):
    def test_balance_and_fairness_csv_keep_typed_target_digits(self) -> None:
        quality = {
            "per_label_final": {"cat": 1, "dog": 1},
            "final_box_counts_by_label": None,
        }
        balance = balance_csv(
            balance_report(
                quality,
                parse_targets("cat=0.1234567\ndog=99.8765433"),
            )
        )
        self.assertEqual(_targets(balance), {"cat": "0.1234567", "dog": "99.8765433"})
        fairness = fairness_csv(
            fairness_report(
                {"Mona": 1, "Sara": 1},
                0,
                parse_fairness_targets(
                    "Mona=0.1234567\nSara=99.8765433", ["Mona", "Sara"]
                ),
            )
        )
        self.assertEqual(
            _targets(fairness), {"Mona": "0.1234567", "Sara": "99.8765433"}
        )
        trailing = balance_csv(
            balance_report(
                quality,
                parse_targets("cat=50.00\ndog=50.00"),
            )
        )
        self.assertEqual(_targets(trailing), {"cat": "50", "dog": "50"})


if __name__ == "__main__":
    unittest.main()
