"""Theil T inequality of assignment load (sheet 4324).

Worked example first: standing assignments Sara 10, Omar 6,
Mona 4, Karl 5, Nadia 0; total 25 over n=5 rows, shares
.4/.24/.16/.2/0. T = sum s_i * ln(n * s_i)
= .4*ln(2) + .24*ln(1.2) + .16*ln(0.8) + .2*ln(1) + 0
= .277259 + .043757 - .035703 = 0.2853. Equal counts give
T = 0 as a real value; one labeler carrying all among two rows
(7,0) gives ln(2) = 0.6931; no standing assignments is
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


class FairnessTheilTest(unittest.TestCase):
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
        self.assertEqual(f"{report['theil_t']:.4f}", "0.2853")
        rows = list(csv.reader(io.StringIO(fairness_csv(report))))
        header = rows[0]
        self.assertIn("theil_t", header)
        for row in rows[1:]:
            self.assertEqual(row[header.index("theil_t")], "0.2853")

    def test_equal_single_and_empty(self) -> None:
        equal = fairness_report({"A": 5, "B": 5, "C": 5, "D": 5}, 0, None)
        self.assertEqual(equal["theil_t"], Decimal(0))
        single = fairness_report({"A": 7, "B": 0}, 0, None)
        self.assertEqual(f"{single['theil_t']:.4f}", "0.6931")
        empty = fairness_report({"A": 0}, 0, {"A": Decimal(100)})
        self.assertIsNone(empty["theil_t"])
        rows = list(csv.reader(io.StringIO(fairness_csv(empty))))
        self.assertEqual(rows[1][rows[0].index("theil_t")], "undefined")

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
                "fairness-theil", "classification", LABELS, "csv", result
            )
            assert isinstance(batch_id, int)
            store.assign_batch(batch_id, [sara["id"]], 0)
            mine = store.assignments_for_labeler(sara["id"])
            store.reassign_assignment(mine[0]["id"], omar["id"])
            # Sara 3, Omar 1: T = .75*ln(1.5) + .25*ln(0.5) = 0.1308.
            query = urllib.parse.urlencode({"targets": "Sara=50\nOmar=50"})
            for path in (
                f"/batch/{batch_id}/assignment-fairness?{query}",
                f"/batch/{batch_id}/assignment-fairness/print?{query}",
            ):
                status, page = day.get(path)
                self.assertEqual(status, 200)
                self.assertIn("Theil T: 0.1308", page)
            status, raw, _ = day.request(
                "GET", f"/batch/{batch_id}/assignment-fairness.csv?{query}"
            )
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
            header = rows[0]
            self.assertTrue(
                all(row[header.index("theil_t")] == "0.1308" for row in rows[1:])
            )
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
