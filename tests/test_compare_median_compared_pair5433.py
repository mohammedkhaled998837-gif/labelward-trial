"""Median compared tasks per labeler pair on batch compare.

Hand-calculated first: the left batch's pairs compared 3, 1 and
2 tasks (Alpha-Beta 3, Alpha-Gamma 1, Beta-Gamma 2), sorted
1/2/3, so the median is 2.00 beside Pairs 3. The right batch has
one pair compared on 4 tasks, so its median is 4.00 beside
Pairs 1 and the difference (right minus left) is +2.00. A batch
with no compared pair is undefined, never 0, and a difference
against it is undefined too. In the unit helper, counts
1/2/3/4 give the even median (2+3)/2 = 2.50 and no pair at all
gives None.
"""

import csv
import io
import json
import unittest
from fractions import Fraction

from labelward.batch_compare import median_compare_compared_per_pair
from tests.http_helper import HttpDay

ALPHA, BETA, GAMMA = 11, 12, 13


def pair_file5433(tasks: list[tuple[int, int]]) -> bytes:
    rows = []
    for no, (first, second) in enumerate(tasks, start=1):
        rows.append(
            {
                "id": no,
                "data": {"text": f"message {no}"},
                "annotations": [
                    {
                        "id": no * 100 + who,
                        "result": [
                            {
                                "id": f"r{no}-{who}",
                                "from_name": "sentiment",
                                "to_name": "text",
                                "type": "choices",
                                "value": {"choices": ["positive"]},
                            }
                        ],
                        "was_cancelled": False,
                        "completed_by": who,
                    }
                    for who in (first, second)
                ],
                "predictions": [],
            }
        )
    return json.dumps(rows).encode()


class CompareMedianComparedPair5433Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        # Left: Alpha-Beta 3 tasks, Alpha-Gamma 1, Beta-Gamma 2.
        self.left = self._import(
            "left5433",
            [(ALPHA, BETA)] * 3 + [(ALPHA, GAMMA)] + [(BETA, GAMMA)] * 2,
        )
        # Right: one pair, Alpha-Beta, compared on 4 tasks.
        self.right = self._import("right5433", [(ALPHA, BETA)] * 4)
        # Empty: one task, one annotator, so no compared pair.
        self.empty = self._import("empty5433", [(ALPHA, ALPHA)])

    def tearDown(self) -> None:
        self.day.close()

    def _import(self, name: str, tasks: list[tuple[int, int]]) -> int:
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": name,
                "format": "label_studio",
                "task_type": "classification",
                "label_set": "positive\nnegative",
                "encoding": "utf-8",
                "text_field": "text",
                "image_field": "image",
                "label_from_name": "sentiment",
                "date_field": "",
                "annotator_map": "11=Alpha5433\n12=Beta5433\n13=Gamma5433",
                "date_order": "unambiguous",
            },
            "batch_file",
            f"{name}.json",
            pair_file5433(tasks),
        )
        self.assertEqual(status, 303, location)
        self.assertNotIn("err=", location or "")
        for batch in self.store.list_batches():
            if batch["name"] == name:
                return int(batch["id"])
        raise AssertionError(f"batch {name} was not imported")

    def test_unit_median(self) -> None:
        self.assertEqual(median_compare_compared_per_pair([3, 1, 2]), Fraction(2))
        self.assertEqual(median_compare_compared_per_pair([1, 2, 3, 4]), Fraction(5, 2))
        self.assertEqual(median_compare_compared_per_pair([4]), Fraction(4))
        self.assertIsNone(median_compare_compared_per_pair([]))

    def test_screen_print_and_csv(self) -> None:
        report = self.store.batch_compare(self.left, self.right)
        self.assertEqual(report["left"]["pairs"], 3)
        self.assertEqual(
            report["left"]["median_compare_compared_per_pair"], Fraction(2)
        )
        self.assertEqual(report["right"]["pairs"], 1)
        self.assertEqual(
            report["right"]["median_compare_compared_per_pair"], Fraction(4)
        )
        self.assertEqual(report["difference"]["pairs"], -2)
        self.assertEqual(
            report["difference"]["median_compare_compared_per_pair"],
            Fraction(2),
        )
        for path in (
            f"/batch-compare?left={self.left}&right={self.right}",
            f"/batch-compare/print?left={self.left}&right={self.right}",
        ):
            status, page = self.day.get(path)
            self.assertEqual(status, 200, path)
            self.assertIn("Median compared per pair", page)
            self.assertIn("2.00", page)
            self.assertIn("4.00", page)
            self.assertIn("+2.00", page)
        status, raw = self.day.get(
            f"/batch-compare.csv?left={self.left}&right={self.right}"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertEqual(
            [row["median_compare_compared_per_pair"] for row in rows],
            ["2.00", "4.00", "2.00"],
        )
        self.assertEqual([row["pairs"] for row in rows], ["3", "1", "-2"])

    def test_no_pair_is_undefined(self) -> None:
        report = self.store.batch_compare(self.left, self.empty)
        self.assertEqual(report["right"]["pairs"], 0)
        self.assertIsNone(report["right"]["median_compare_compared_per_pair"])
        self.assertIsNone(report["difference"]["median_compare_compared_per_pair"])
        status, page = self.day.get(
            f"/batch-compare?left={self.left}&right={self.empty}"
        )
        self.assertEqual(status, 200)
        self.assertIn("Median compared per pair", page)
        self.assertIn("undefined", page)
        status, raw = self.day.get(
            f"/batch-compare.csv?left={self.left}&right={self.empty}"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertEqual(
            [row["median_compare_compared_per_pair"] for row in rows],
            ["2.00", "undefined", "undefined"],
        )


if __name__ == "__main__":
    unittest.main()
