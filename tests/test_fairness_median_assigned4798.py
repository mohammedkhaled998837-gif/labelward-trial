"""Median standing assignments per labeler (sheet 4798).

Worked example first: standing assignments Sara 10, Omar 6,
Mona 4, Karl 5; sorted counts 4, 5, 6, 10, so the median
(middle value, or the mean of the two middle values for an
even count, NIST/SEMATECH e-Handbook 1.3.5.1) is
(5 + 6) / 2 = 5.50 beside the standing total 25. A zero-count
row still counts as a row: counts 7 and 0 give median 3.50.
No standing assignments is undefined, never 0.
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


class FairnessMedianAssignedTest(unittest.TestCase):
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
        self.assertEqual(f"{report['median_assigned']:.2f}", "5.50")
        rows = list(csv.reader(io.StringIO(fairness_csv(report))))
        header = rows[0]
        self.assertIn("median_assigned", header)
        for row in rows[1:]:
            self.assertEqual(row[header.index("median_assigned")], "5.5000")

    def test_odd_zero_row_and_empty(self) -> None:
        odd = fairness_report({"A": 9, "B": 1, "C": 4}, 0, None)
        self.assertEqual(f"{odd['median_assigned']:.2f}", "4.00")
        zero_row = fairness_report({"A": 7, "B": 0}, 0, None)
        self.assertEqual(f"{zero_row['median_assigned']:.2f}", "3.50")
        empty = fairness_report({"A": 0}, 0, {"A": Decimal(100)})
        self.assertIsNone(empty["median_assigned"])
        rows = list(csv.reader(io.StringIO(fairness_csv(empty))))
        self.assertEqual(rows[1][rows[0].index("median_assigned")], "undefined")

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
                "fairness-median", "classification", LABELS, "csv", result
            )
            assert isinstance(batch_id, int)
            store.assign_batch(batch_id, [sara["id"]], 0)
            mine = store.assignments_for_labeler(sara["id"])
            store.reassign_assignment(mine[0]["id"], omar["id"])
            # Sara 3, Omar 1: median (1 + 3) / 2 = 2.00.
            query = urllib.parse.urlencode({"targets": "Sara=50\nOmar=50"})
            for path in (
                f"/batch/{batch_id}/assignment-fairness?{query}",
                f"/batch/{batch_id}/assignment-fairness/print?{query}",
            ):
                status, page = day.get(path)
                self.assertEqual(status, 200)
                self.assertIn("Median assigned: 2.00", page)
            status, raw, _ = day.request(
                "GET", f"/batch/{batch_id}/assignment-fairness.csv?{query}"
            )
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
            header = rows[0]
            self.assertTrue(
                all(
                    row[header.index("median_assigned")] == "2.0000" for row in rows[1:]
                )
            )
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
