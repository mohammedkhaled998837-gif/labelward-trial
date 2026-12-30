"""Box Dice beside IoU, worked example first (sheet 4474).

A car[0,0,10,10] vs B car[5,0,10,10]: intersection 50, areas 100
and 100, Dice = 2*50/(100+100) = 0.5000 beside IoU 50/150 = 0.3333.
Identical car pair: Dice 1.0000. Mean Dice of the two matched pairs
= (0.5 + 1) / 2 = 0.7500 beside mean IoU 2/3 = 0.6667.
No matched boxes: mean Dice is undefined, never an invented 0.
"""

import unittest

from labelward.box_agreement import box_agreement_csv, box_dice, match_boxes

A = [
    {"label": "car", "bbox": [0.0, 0.0, 10.0, 10.0], "coord": "pixels"},
    {"label": "car", "bbox": [20.0, 20.0, 10.0, 10.0], "coord": "pixels"},
]
B = [
    {"label": "car", "bbox": [5.0, 0.0, 10.0, 10.0], "coord": "pixels"},
    {"label": "car", "bbox": [20.0, 20.0, 10.0, 10.0], "coord": "pixels"},
]


class BoxDiceTest(unittest.TestCase):
    def test_dice_values(self) -> None:
        self.assertAlmostEqual(box_dice(A[0]["bbox"], B[0]["bbox"]), 0.5)
        self.assertEqual(box_dice(A[1]["bbox"], B[1]["bbox"]), 1.0)
        self.assertEqual(box_dice([0.0, 0.0, 10.0, 10.0], [20.0, 0.0, 10.0, 10.0]), 0.0)
        with self.assertRaisesRegex(ValueError, "degenerate"):
            box_dice([0.0, 0.0, 0.0, 10.0], B[0]["bbox"])

    def test_matched_pairs_mean_and_csv(self) -> None:
        result = match_boxes(A, B, 0.3)
        self.assertEqual(len(result["matched"]), 2)
        self.assertAlmostEqual(result["matched"][0]["dice"], 0.5)
        self.assertAlmostEqual(result["matched"][1]["dice"], 1.0)
        self.assertAlmostEqual(result["mean_dice"] or 0, 0.75)
        self.assertAlmostEqual(result["mean_iou"] or 0, 2 / 3)
        csv_text = box_agreement_csv(
            {
                "threshold": 0.3,
                "tasks_compared": 1,
                "matched": 2,
                "missing": 0,
                "extra": 0,
                "mean_iou": result["mean_iou"],
                "median_iou": result["median_iou"],
                "mean_dice": result["mean_dice"],
                "rows": [
                    {
                        "external_id": "t1",
                        "labeler_a": "Sara",
                        "labeler_b": "Omar",
                        "match": result,
                    }
                ],
            }
        )
        self.assertIn("dice", csv_text.splitlines()[0])
        self.assertIn("0.5000", csv_text)
        self.assertIn("1.0000", csv_text)

    def test_no_match_mean_undefined(self) -> None:
        result = match_boxes(A, B, 0.9)
        self.assertEqual(len(result["matched"]), 1)
        empty = match_boxes(
            A,
            [{"label": "dog", "bbox": [0.0, 0.0, 10.0, 10.0], "coord": "pixels"}],
            0.3,
        )
        self.assertEqual(empty["matched"], [])
        self.assertIsNone(empty["mean_dice"])
        self.assertIsNone(empty["mean_iou"])


if __name__ == "__main__":
    unittest.main()
