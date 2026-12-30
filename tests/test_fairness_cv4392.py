"""Coefficient of variation of assignment load (sheet 4392).

Worked example first: standing assignments Sara 10, Omar 6,
Mona 4, Karl 5, Nadia 0; total 25 over 5 rows, mean 5.
Squared counts sum to 100+36+16+25+0 = 177, so the population
variance is 177/5 - 25 = 10.4, the standard deviation is
sqrt(10.4) = 3.2249, and CV = 3.2249/5 = 0.6450. Equal counts
give CV = 0 as a real value; one labeler carrying all among
two rows (7,0) gives mean 3.5, sd 3.5, CV = 1.0000; no
standing assignments is undefined, never 0.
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


class FairnessCvTest(unittest.TestCase):
    def test_report_and_csv_worked_example(self) -> None:
        report = fairness_report(
            {"Sara": 10, "Omar": 6, "Mona": 4, "Karl": 5, "Nadia": 0},
            1,
            {
                "Sara": Decimal(50),
                "Omar": Decimal(30),
                "Mona": Decimal(20),
                "Karl": Decimal(0),
                "Nadia": Decimal(0),
            },
        )
        self.assertEqual(f"{report['coefficient_of_variation']:.4f}", "0.6450")
        rows = list(csv.reader(io.StringIO(fairness_csv(report))))
        header = rows[0]
        self.assertIn("coefficient_of_variation", header)
        for row in rows[1:]:
            self.assertEqual(row[header.index("coefficient_of_variation")], "0.6450")

    def test_equal_single_and_empty(self) -> None:
        equal = fairness_report({"A": 5, "B": 5, "C": 5, "D": 5}, 0, None)
        self.assertEqual(equal["coefficient_of_variation"], Decimal(0))
        single = fairness_report({"A": 7, "B": 0}, 0, None)
        self.assertEqual(f"{single['coefficient_of_variation']:.4f}", "1.0000")
        empty = fairness_report({"A": 0}, 0, {"A": Decimal(100)})
        self.assertIsNone(empty["coefficient_of_variation"])
        rows = list(csv.reader(io.StringIO(fairness_csv(empty))))
        self.assertEqual(
            rows[1][rows[0].index("coefficient_of_variation")], "undefined"
        )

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
                "fairness-cv", "classification", LABELS, "csv", result
            )
            assert isinstance(batch_id, int)
            store.assign_batch(batch_id, [sara["id"]], 0)
            mine = store.assignments_for_labeler(sara["id"])
            store.reassign_assignment(mine[0]["id"], omar["id"])
            # Sara 3, Omar 1: mean 2, sd 1, CV = 0.5000.
            query = urllib.parse.urlencode({"targets": "Sara=50\nOmar=50"})
            for path in (
                f"/batch/{batch_id}/assignment-fairness?{query}",
                f"/batch/{batch_id}/assignment-fairness/print?{query}",
            ):
                status, page = day.get(path)
                self.assertEqual(status, 200)
                self.assertIn("Coefficient of variation: 0.5000", page)
            status, raw, _ = day.request(
                "GET", f"/batch/{batch_id}/assignment-fairness.csv?{query}"
            )
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
            header = rows[0]
            self.assertTrue(
                all(
                    row[header.index("coefficient_of_variation")] == "0.5000"
                    for row in rows[1:]
                )
            )
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
