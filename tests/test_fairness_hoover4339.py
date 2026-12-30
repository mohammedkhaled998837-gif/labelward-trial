"""Hoover index of assignment load (sheet 4339).

Worked example first: standing assignments Sara 10, Omar 6,
Mona 4, Karl 5, Nadia 0; total 25 over 5 rows, shares
.4/.24/.16/.2/0 against the equal share .2. Gaps sum to
.2+.04+.04+0+.2 = .48, so H = .48/2 = 0.2400: that share of
the assignments would have to move for equal load. Equal counts
give H = 0 as a real value; one labeler carrying all among two
rows (7,0) gives (.5+.5)/2 = 0.5000; no standing assignments
is undefined, never 0.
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


class FairnessHooverTest(unittest.TestCase):
    def test_report_and_csv_hand_example(self) -> None:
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
        self.assertEqual(f"{report['hoover_index']:.4f}", "0.2400")
        rows = list(csv.reader(io.StringIO(fairness_csv(report))))
        header = rows[0]
        self.assertIn("hoover_index", header)
        for row in rows[1:]:
            self.assertEqual(row[header.index("hoover_index")], "0.2400")

    def test_equal_single_and_empty(self) -> None:
        equal = fairness_report({"A": 5, "B": 5, "C": 5, "D": 5}, 0, None)
        self.assertEqual(equal["hoover_index"], Decimal(0))
        single = fairness_report({"A": 7, "B": 0}, 0, None)
        self.assertEqual(f"{single['hoover_index']:.4f}", "0.5000")
        empty = fairness_report({"A": 0}, 0, {"A": Decimal(100)})
        self.assertIsNone(empty["hoover_index"])
        rows = list(csv.reader(io.StringIO(fairness_csv(empty))))
        self.assertEqual(rows[1][rows[0].index("hoover_index")], "undefined")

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
                "fairness-hoover", "classification", LABELS, "csv", result
            )
            assert isinstance(batch_id, int)
            store.assign_batch(batch_id, [sara["id"]], 0)
            mine = store.assignments_for_labeler(sara["id"])
            store.reassign_assignment(mine[0]["id"], omar["id"])
            # Sara 3, Omar 1: shares .75/.25, gaps .25+.25, H = 0.2500.
            query = urllib.parse.urlencode({"targets": "Sara=50\nOmar=50"})
            for path in (
                f"/batch/{batch_id}/assignment-fairness?{query}",
                f"/batch/{batch_id}/assignment-fairness/print?{query}",
            ):
                status, page = day.get(path)
                self.assertEqual(status, 200)
                self.assertIn("Hoover index: 0.2500", page)
            status, raw, _ = day.request(
                "GET", f"/batch/{batch_id}/assignment-fairness.csv?{query}"
            )
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
            header = rows[0]
            self.assertTrue(
                all(row[header.index("hoover_index")] == "0.2500" for row in rows[1:])
            )
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
