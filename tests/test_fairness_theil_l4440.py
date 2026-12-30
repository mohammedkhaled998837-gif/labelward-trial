"""Theil L (mean log deviation) of assignment load (sheet 4440).

Worked example first: standing assignments Sara 10, Omar 6,
Mona 4, Karl 5; total 25 over 4 rows, mean 6.25. Theil L is
the mean of ln(mean / count):
(ln(6.25/10) + ln(6.25/6) + ln(6.25/4) + ln(6.25/5)) / 4
= 0.0601. Equal counts give 0 as a real value; a zero-count
row makes ln(mean / 0) undefined, so the index is undefined,
never a large invented number; no standing assignments is
undefined, never 0.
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


class FairnessTheilLTest(unittest.TestCase):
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
        self.assertEqual(f"{report['theil_l']:.4f}", "0.0601")
        rows = list(csv.reader(io.StringIO(fairness_csv(report))))
        header = rows[0]
        self.assertIn("theil_l", header)
        for row in rows[1:]:
            self.assertEqual(row[header.index("theil_l")], "0.0601")

    def test_equal_zero_row_and_empty(self) -> None:
        equal = fairness_report({"A": 5, "B": 5, "C": 5}, 0, None)
        self.assertEqual(f"{equal['theil_l']:.4f}", "0.0000")
        zero_row = fairness_report({"A": 7, "B": 0}, 0, {"A": Decimal(100)})
        self.assertIsNone(zero_row["theil_l"])
        rows = list(csv.reader(io.StringIO(fairness_csv(zero_row))))
        self.assertEqual(rows[1][rows[0].index("theil_l")], "undefined")
        empty = fairness_report({"A": 0}, 0, {"A": Decimal(100)})
        self.assertIsNone(empty["theil_l"])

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
                "fairness-theil-l", "classification", LABELS, "csv", result
            )
            assert isinstance(batch_id, int)
            store.assign_batch(batch_id, [sara["id"]], 0)
            mine = store.assignments_for_labeler(sara["id"])
            store.reassign_assignment(mine[0]["id"], omar["id"])
            # Sara 3, Omar 1: mean 2, Theil L is
            # (ln(2/3) + ln(2/1)) / 2 = 0.1438.
            query = urllib.parse.urlencode({"targets": "Sara=50\nOmar=50"})
            for path in (
                f"/batch/{batch_id}/assignment-fairness?{query}",
                f"/batch/{batch_id}/assignment-fairness/print?{query}",
            ):
                status, page = day.get(path)
                self.assertEqual(status, 200)
                self.assertIn("Theil L (mean log deviation): 0.1438", page)
            status, raw, _ = day.request(
                "GET", f"/batch/{batch_id}/assignment-fairness.csv?{query}"
            )
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
            header = rows[0]
            self.assertTrue(
                all(row[header.index("theil_l")] == "0.1438" for row in rows[1:])
            )
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
