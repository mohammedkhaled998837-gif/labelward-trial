"""Median submitted per labeler in the chosen period.

Hand-calculated first: Sara submits 9, Omar 2, Mona 4, and Karl
is assigned 3 and submits 0, so the submitted counts sorted are
0, 2, 4, 9 and the median is (2 + 4) / 2 = 3.00 beside the four
labeler rows, on the Month screen, the printable month sheet,
the printable month labelers sheet, every month CSV row, every
month-labelers CSV row, the Markdown report, and JSON (3.0).
Adding Layla with 1 submitted makes the counts 0, 1, 2, 4, 9
and the median 2.00. A period with no labeler row has an
undefined median, never 0, and no typical submitted count is
invented.
"""

import csv
import io
import json
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]
PERIOD = "start=2000-01-01&end=2100-01-01"


class MonthMedianSubmittedTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self._labeler_batch("Sara4965", 9, 9)
        self._labeler_batch("Omar4965", 2, 2)
        self._labeler_batch("Mona4965", 4, 4)
        self._labeler_batch("Karl4965", 3, 0)

    def tearDown(self) -> None:
        self.day.close()

    def _labeler_batch(self, name: str, tasks: int, submit: int) -> None:
        labeler, _ = self.store.add_labeler(name)
        lines = ["id,text"] + [f"t-{i},message {i}" for i in range(tasks)]
        result = parse_csv("\n".join(lines) + "\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            f"Batch {name}", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.store.assign_batch(batch_id, [labeler["id"]], 0)
        assignments = [
            a
            for a in self.store.assignments_for_labeler(labeler["id"])
            if a["batch_id"] == batch_id
        ]
        self.assertEqual(len(assignments), tasks)
        for assignment in assignments[:submit]:
            self.store.submit(assignment["id"], [{"label": "positive"}])

    def test_median_submitted_everywhere(self) -> None:
        month = self.store.month("2000-01-01", "2100-01-01")
        self.assertEqual(
            sorted(p["submitted"] for p in month["per_labeler"]), [0, 2, 4, 9]
        )
        self.assertEqual(month["median_submitted_per_labeler"], 3.0)
        for path in (
            f"/month?{PERIOD}",
            f"/month/print?{PERIOD}",
            f"/month/labelers/print?{PERIOD}",
        ):
            status, page = self.day.get(path)
            self.assertEqual(status, 200, path)
            self.assertIn("Median submitted per labeler: 3.00", page, path)
        for path in (f"/month.csv?{PERIOD}", f"/month/labelers.csv?{PERIOD}"):
            status, raw = self.day.get(path)
            self.assertEqual(status, 200, path)
            rows = list(csv.DictReader(io.StringIO(raw)))
            self.assertTrue(rows, path)
            for row in rows:
                self.assertEqual(row["median_submitted_per_labeler"], "3.00", path)
        status, report = self.day.get(f"/month/report.md?{PERIOD}")
        self.assertEqual(status, 200)
        self.assertIn("Median submitted per labeler: 3.00", report)
        status, raw_json = self.day.get(f"/month/report.json?{PERIOD}")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(raw_json)["median_submitted_per_labeler"], 3.0)

        self._labeler_batch("Layla4965", 1, 1)
        month = self.store.month("2000-01-01", "2100-01-01")
        self.assertEqual(
            sorted(p["submitted"] for p in month["per_labeler"]), [0, 1, 2, 4, 9]
        )
        self.assertEqual(month["median_submitted_per_labeler"], 2.0)
        status, page = self.day.get(f"/month?{PERIOD}")
        self.assertEqual(status, 200)
        self.assertIn("Median submitted per labeler: 2.00", page)

    def test_empty_period_median_undefined(self) -> None:
        month = self.store.month("1990-01-01", "1990-01-31")
        self.assertEqual(month["per_labeler"], [])
        self.assertIsNone(month["median_submitted_per_labeler"])
        status, raw = self.day.get("/month.csv?start=1990-01-01&end=1990-01-31")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["median_submitted_per_labeler"], "")
        status, raw = self.day.get(
            "/month/labelers.csv?start=1990-01-01&end=1990-01-31"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertEqual(rows, [])
        self.assertIn("median_submitted_per_labeler", raw.splitlines()[0])
        status, report = self.day.get(
            "/month/report.md?start=1990-01-01&end=1990-01-31"
        )
        self.assertEqual(status, 200)
        self.assertIn("Median submitted per labeler: undefined", report)
        status, raw_json = self.day.get(
            "/month/report.json?start=1990-01-01&end=1990-01-31"
        )
        self.assertEqual(status, 200)
        self.assertIsNone(json.loads(raw_json)["median_submitted_per_labeler"])


if __name__ == "__main__":
    unittest.main()
