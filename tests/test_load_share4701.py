"""Share of open load beside utilization on the labeler load page.

Hand-calculated first: Sara open 6, Omar open 3, Mona open 0, so
the open total is 9 and the shares are 6/9 = 66.67 percent,
3/9 = 33.33 percent, and a real 0.00 percent for Mona. With no
open assignments at all the share is undefined, never 0 or 100.
"""

import csv
import io
import unittest
from urllib.parse import urlencode

from labelward.labeler_load import load_csv, load_report
from tests.http_helper import HttpDay


class LoadShareTest(unittest.TestCase):
    def test_share_of_open_load_hand_example(self) -> None:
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
        rows = {row["labeler"]: row for row in report["rows"]}
        self.assertEqual(str(rows["Sara"]["share_of_open_load_percent"]), "66.67")
        self.assertEqual(str(rows["Omar"]["share_of_open_load_percent"]), "33.33")
        self.assertEqual(str(rows["Mona"]["share_of_open_load_percent"]), "0.00")
        csv_rows = list(csv.reader(io.StringIO(load_csv(report))))
        self.assertIn("share_of_open_load_percent", csv_rows[0])
        column = csv_rows[0].index("share_of_open_load_percent")
        by_name = {row[0]: row for row in csv_rows[1:]}
        self.assertEqual(by_name["Sara"][column], "66.67")
        self.assertEqual(by_name["Omar"][column], "33.33")
        self.assertEqual(by_name["Mona"][column], "0.00")

    def test_no_open_load_share_is_undefined(self) -> None:
        report = load_report(["Sara"], {"Sara": {"pending": 0}}, 0, {"Sara": 5})
        self.assertIsNone(report["rows"][0]["share_of_open_load_percent"])
        csv_rows = list(csv.reader(io.StringIO(load_csv(report))))
        column = csv_rows[0].index("share_of_open_load_percent")
        self.assertEqual(csv_rows[1][column], "undefined")

    def test_screen_and_print_show_share(self) -> None:
        day = HttpDay()
        try:
            store = day.store
            sara, _ = store.add_labeler("Sara")
            omar, _ = store.add_labeler("Omar")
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
            self.assertIn("Share of open load %", page)
            self.assertIn("66.67", page)
            self.assertIn("33.33", page)
            status, printed = day.get(f"/labeler-load/print?{query}")
            self.assertEqual(status, 200)
            self.assertIn("Share of open load %", printed)
            self.assertIn("66.67", printed)
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
