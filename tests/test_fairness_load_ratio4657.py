"""Busiest-to-least load ratio of assignment counts (sheet 4657).

Worked example first: standing assignments Sara 10, Omar 6,
Mona 4, Karl 5, so the busiest row carries 10 and the least
loaded carries 4 and the ratio beside Jain's index is
10 / 4 = 2.5000. Equal counts give 1.0000 as a real value; a
zero-count row makes the ratio undefined (division by zero is
never replaced by an invented number), and no standing
assignments is undefined, never 0.
"""

import csv
import io
import unittest
import urllib.parse
from decimal import Decimal

from labelward.assignment_fairness import fairness_csv, fairness_report
from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class FairnessLoadRatioTest(unittest.TestCase):
    def test_report_and_csv_worked_example(self) -> None:
        report = fairness_report(
            {"Sara": 10, "Omar": 6, "Mona": 4, "Karl": 5},
            1,
            {
                "Sara": Decimal(50),
                "Omar": Decimal(30),
                "Mona": Decimal(20),
                "Karl": Decimal(0),
            },
        )
        self.assertEqual(f"{report['busiest_to_least_ratio']:.4f}", "2.5000")
        rows = list(csv.reader(io.StringIO(fairness_csv(report))))
        header = rows[0]
        self.assertIn("busiest_to_least_ratio", header)
        for row in rows[1:]:
            self.assertEqual(row[header.index("busiest_to_least_ratio")], "2.5000")

    def test_equal_zero_and_empty(self) -> None:
        equal = fairness_report({"A": 5, "B": 5, "C": 5}, 0, None)
        self.assertEqual(f"{equal['busiest_to_least_ratio']:.4f}", "1.0000")
        zero = fairness_report({"A": 7, "B": 0}, 0, None)
        self.assertIsNone(zero["busiest_to_least_ratio"])
        empty = fairness_report({"A": 0}, 0, {"A": Decimal(100)})
        self.assertIsNone(empty["busiest_to_least_ratio"])
        rows = list(csv.reader(io.StringIO(fairness_csv(empty))))
        self.assertEqual(rows[1][rows[0].index("busiest_to_least_ratio")], "undefined")

    def test_screen_print_and_csv_agree(self) -> None:
        day = HttpDay()
        try:
            store = day.store
            sara, _ = store.add_labeler("Sara")
            omar, _ = store.add_labeler("Omar")
            result = parse_csv(
                "id,text\n" + "\n".join(f"t-{i},message {i}" for i in range(4)) + "\n",
                LABELS,
            )
            self.assertFalse(result["errors"])
            batch_id, _ = store.create_batch_from_import(
                "fairness-load-ratio", "classification", LABELS, "csv", result
            )
            assert isinstance(batch_id, int)
            store.assign_batch(batch_id, [sara["id"]], 0)
            mine = store.assignments_for_labeler(sara["id"])
            store.reassign_assignment(mine[0]["id"], omar["id"])
            # Sara 3, Omar 1: ratio = 3 / 1 = 3.0000.
            query = urllib.parse.urlencode({"targets": "Sara=50\nOmar=50"})
            for path in (
                f"/batch/{batch_id}/assignment-fairness?{query}",
                f"/batch/{batch_id}/assignment-fairness/print?{query}",
            ):
                status, page = day.get(path)
                self.assertEqual(status, 200)
                self.assertIn("Busiest-to-least load ratio: 3.0000", page)
            status, raw, _ = day.request(
                "GET", f"/batch/{batch_id}/assignment-fairness.csv?{query}"
            )
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
            header = rows[0]
            self.assertTrue(
                all(
                    row[header.index("busiest_to_least_ratio")] == "3.0000"
                    for row in rows[1:]
                )
            )
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
