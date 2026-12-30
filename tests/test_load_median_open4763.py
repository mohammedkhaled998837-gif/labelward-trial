"""Median open load per roster labeler beside the share.

Hand-calculated first: open loads Sara 6, Omar 3, Mona 0 order as
0, 3, 6, so the median is 3.00 open assignments (the mean would be
9/3 = 3.00 too, so a fourth labeler separates them: adding Laila
10 orders 0, 3, 6, 10 and the median is (3+6)/2 = 4.50 while the
mean is 19/4 = 4.75). Every roster labeler weighs equally,
including one with nothing open; an empty roster is undefined,
never 0, and a roster where nobody has open work has a real
median of 0.00.
"""

import csv
import io
import unittest
from urllib.parse import urlencode

from labelward.labeler_load import load_csv, load_report
from tests.http_helper import HttpDay


class LoadMedianOpenTest(unittest.TestCase):
    def test_median_open_load_hand_example(self) -> None:
        report = load_report(
            ["Sara", "Omar", "Mona"],
            {
                "Sara": {"pending": 5, "rework": 1},
                "Omar": {"pending": 3, "rework": 0},
                "Mona": {"pending": 0, "rework": 0},
            },
            0,
            {"Sara": 5, "Omar": 3},
        )
        self.assertEqual(str(report["median_open_load"]), "3.00")
        csv_rows = list(csv.reader(io.StringIO(load_csv(report))))
        self.assertIn("median_open_load", csv_rows[0])
        column = csv_rows[0].index("median_open_load")
        self.assertEqual([row[column] for row in csv_rows[1:]], ["3.00"] * 3)

    def test_even_count_and_empty_roster(self) -> None:
        report = load_report(
            ["Sara", "Omar", "Mona", "Laila"],
            {
                "Sara": {"pending": 6},
                "Omar": {"pending": 3},
                "Mona": {"pending": 0},
                "Laila": {"pending": 10},
            },
            0,
            {"Sara": 5},
        )
        self.assertEqual(str(report["median_open_load"]), "4.50")
        nobody_open = load_report(["Sara", "Omar"], {}, 0, {"Sara": 5})
        self.assertEqual(str(nobody_open["median_open_load"]), "0.00")
        empty = load_report([], {}, 0, {})
        self.assertIsNone(empty["median_open_load"])

    def test_screen_and_print_show_median(self) -> None:
        day = HttpDay()
        try:
            store = day.store
            sara, _ = store.add_labeler("Sara")
            omar, _ = store.add_labeler("Omar")
            store.add_labeler("Mona")
            from labelward.import_csv import parse_csv

            labels = ["positive", "negative"]
            for name, tasks, labeler in (
                ("batch-a", 6, sara),
                ("batch-b", 3, omar),
            ):
                lines = ["id,text"] + [f"{name}-{i},message {i}" for i in range(tasks)]
                result = parse_csv("\n".join(lines) + "\n", labels)
                self.assertFalse(result["errors"])
                batch_id, _ = store.create_batch_from_import(
                    name, "classification", labels, "csv", result
                )
                assert isinstance(batch_id, int)
                store.assign_batch(batch_id, [labeler["id"]], 0)
            query = urlencode({"capacities": "Sara=5\nOmar=3"})
            status, page = day.get(f"/labeler-load?{query}")
            self.assertEqual(status, 200)
            self.assertIn("median open load 3.00", page)
            status, printed = day.get(f"/labeler-load/print?{query}")
            self.assertEqual(status, 200)
            self.assertIn("median open load 3.00", printed)
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
