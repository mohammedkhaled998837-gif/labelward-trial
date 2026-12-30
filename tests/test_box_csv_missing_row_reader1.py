"""Box agreement CSV rows keep every value under its own header.

Hand expectation: the header has 12 columns (task, labeler_a,
labeler_b, outcome, label, box_a, box_b, iou, dice, median_iou,
threshold, method). One missing cat box at threshold 0.5 with no
matched pair must print 12 fields: box_b, iou and dice empty,
median_iou "undefined", threshold 0.5, method "optimal". A problem
row (degenerate box) likewise: label holds the problem text, the
four box/iou/dice fields empty, then undefined, 0.5, optimal.
"""

import csv
import io
import unittest

from labelward.box_agreement import box_agreement_csv, match_boxes


class BoxCsvMissingRowTest(unittest.TestCase):
    def test_missing_and_problem_rows_align_with_header(self) -> None:
        match = match_boxes(
            [
                {"label": "cat", "bbox": [0.0, 0.0, 10.0, 10.0]},
                {"label": "dog", "bbox": [0.0, 0.0, 0.0, 10.0]},
            ],
            [],
            0.5,
        )
        rows = list(
            csv.reader(
                io.StringIO(
                    box_agreement_csv(
                        {
                            "threshold": 0.5,
                            "tasks_compared": 1,
                            "matched": 0,
                            "missing": 1,
                            "extra": 0,
                            "mean_iou": None,
                            "median_iou": None,
                            "mean_dice": None,
                            "rows": [
                                {
                                    "external_id": "t1",
                                    "labeler_a": "Sara",
                                    "labeler_b": "Omar",
                                    "match": match,
                                }
                            ],
                        }
                    )
                )
            )
        )
        self.assertEqual(len(rows[0]), 12)
        missing = next(row for row in rows[1:] if row[3] == "missing")
        self.assertEqual(
            missing,
            [
                "t1",
                "Sara",
                "Omar",
                "missing",
                "cat",
                "[0.0, 0.0, 10.0, 10.0]",
                "",
                "",
                "",
                "undefined",
                "0.5",
                "optimal",
            ],
        )
        problem = next(row for row in rows[1:] if row[3] == "problem")
        self.assertEqual(len(problem), 12)
        self.assertEqual(problem[5:9], ["", "", "", ""])
        self.assertEqual(problem[9:], ["undefined", "0.5", "optimal"])


if __name__ == "__main__":
    unittest.main()
