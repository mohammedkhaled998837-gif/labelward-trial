"""Total variation distance for assignment fairness (sheet 4162).

Worked example first: standing assignments Sara 3, Omar 1 of 4,
so actual shares are 75% and 25%. Entered targets Sara=50 and
Omar=50. Absolute differences are 25 and 25 percentage points;
total variation distance is half their sum: 25.0000 percentage
points. If Omar's target line is omitted (Sara=100 alone), the
distance is undefined, never computed by silently treating the
omitted target as 0.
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


class FairnessTvdTest(unittest.TestCase):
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
        # Actual 40/24/16/20/0; |diff| 10+6+4+20+0=40; half = 20.
        self.assertEqual(report["total_variation_percent_points"], Decimal("20"))
        rows = list(csv.reader(io.StringIO(fairness_csv(report))))
        self.assertEqual(rows[0][-1], "total_variation_percent_points")
        self.assertTrue(all(row[-1] == "20.0000" for row in rows[1:]))

    def test_undefined_without_complete_targets_or_load(self) -> None:
        incomplete = fairness_report({"Sara": 3, "Omar": 1}, 0, {"Sara": Decimal(100)})
        self.assertIsNone(incomplete["total_variation_percent_points"])
        rows = list(csv.reader(io.StringIO(fairness_csv(incomplete))))
        self.assertTrue(all(row[-1] == "undefined" for row in rows[1:]))
        empty = fairness_report({"Sara": 0}, 0, {"Sara": Decimal(100)})
        self.assertIsNone(empty["total_variation_percent_points"])
        no_targets = fairness_report({"Sara": 1}, 0, None)
        self.assertIsNone(no_targets["total_variation_percent_points"])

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
                "fairness-tvd", "classification", LABELS, "csv", result
            )
            assert isinstance(batch_id, int)
            store.assign_batch(batch_id, [sara["id"]], 0)
            mine = store.assignments_for_labeler(sara["id"])
            store.reassign_assignment(mine[0]["id"], omar["id"])
            query = urllib.parse.urlencode({"targets": "Sara=50\nOmar=50"})
            for path in (
                f"/batch/{batch_id}/assignment-fairness?{query}",
                f"/batch/{batch_id}/assignment-fairness/print?{query}",
            ):
                status, page = day.get(path)
                self.assertEqual(status, 200)
                self.assertIn("Total variation distance: 25.0000", page)
            status, raw, _ = day.request(
                "GET", f"/batch/{batch_id}/assignment-fairness.csv?{query}"
            )
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
            self.assertTrue(all(row[-1] == "25.0000" for row in rows[1:]))
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
