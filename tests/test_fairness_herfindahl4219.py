"""Herfindahl concentration of assignment shares (sheet 4219).

Worked example first: standing assignments Sara 10, Omar 6,
Mona 4, Karl 5, Nadia 0 of 25, so shares are .40/.24/.16/.20/0.
Squared shares sum to .16+.0576+.0256+.04+0 = 0.2832, and the
effective number of labelers is 1/0.2832 = 3.5311 (4 dp). Equal
shares over four labelers give 4*(.25^2) = 0.25, effective 4; one
labeler carrying everything gives 1, effective 1; no standing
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


class FairnessHerfindahlTest(unittest.TestCase):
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
        self.assertEqual(report["herfindahl"], Decimal("0.2832"))
        rows = list(csv.reader(io.StringIO(fairness_csv(report))))
        header = rows[0]
        self.assertIn("herfindahl", header)
        self.assertIn("effective_labelers", header)
        for row in rows[1:]:
            self.assertEqual(row[header.index("herfindahl")], "0.2832")
            self.assertEqual(row[header.index("effective_labelers")], "3.5311")

    def test_equal_single_and_empty(self) -> None:
        equal = fairness_report({"A": 5, "B": 5, "C": 5, "D": 5}, 0, None)
        self.assertEqual(equal["herfindahl"], Decimal("0.25"))
        single = fairness_report({"A": 7, "B": 0}, 0, None)
        self.assertEqual(single["herfindahl"], Decimal(1))
        empty = fairness_report({"A": 0}, 0, {"A": Decimal(100)})
        self.assertIsNone(empty["herfindahl"])
        rows = list(csv.reader(io.StringIO(fairness_csv(empty))))
        self.assertEqual(rows[1][rows[0].index("herfindahl")], "undefined")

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
                "fairness-herfindahl", "classification", LABELS, "csv", result
            )
            assert isinstance(batch_id, int)
            store.assign_batch(batch_id, [sara["id"]], 0)
            mine = store.assignments_for_labeler(sara["id"])
            store.reassign_assignment(mine[0]["id"], omar["id"])
            # Sara 3, Omar 1: shares .75/.25, squares .5625+.0625=.6250,
            # effective 1/.625 = 1.6000.
            query = urllib.parse.urlencode({"targets": "Sara=50\nOmar=50"})
            for path in (
                f"/batch/{batch_id}/assignment-fairness?{query}",
                f"/batch/{batch_id}/assignment-fairness/print?{query}",
            ):
                status, page = day.get(path)
                self.assertEqual(status, 200)
                self.assertIn("Herfindahl concentration: 0.6250", page)
                self.assertIn("effective labelers 1.6000", page)
            status, raw, _ = day.request(
                "GET", f"/batch/{batch_id}/assignment-fairness.csv?{query}"
            )
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
            header = rows[0]
            self.assertTrue(
                all(row[header.index("herfindahl")] == "0.6250" for row in rows[1:])
            )
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
