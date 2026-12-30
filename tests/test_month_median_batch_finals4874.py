"""Median finals per batch beside the month totals.

Hand-calculated first: four batches created in the chosen period
hold 0, 1, 3, and 6 finals (Sara and Omar agree positive on each
final; the zero batch's two tasks stay unlabeled), sorted
0, 1, 3, 6, so the median is (1 + 3) / 2 = 2.00 beside 10
finals in total, on screen, print, every CSV row, the Markdown
report, and JSON. A fifth batch with 10 finals makes the sorted
counts 0, 1, 3, 6, 10 and the median 3.00. A period with no
batch has an undefined median, never 0, and no typical batch
size is invented.
"""

import csv
import io
import json
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]
PERIOD = "start=2000-01-01&end=2100-01-01"


class MonthMedianBatchFinalsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.sara, _ = self.store.add_labeler("Sara")
        self.omar, _ = self.store.add_labeler("Omar")
        for name, finals in (
            ("Zero finals", 0),
            ("One final", 1),
            ("Three finals", 3),
            ("Six finals", 6),
        ):
            self._batch(name, finals)

    def tearDown(self) -> None:
        self.day.close()

    def _batch(self, name: str, finals: int) -> None:
        tasks = finals if finals else 2
        lines = ["id,text"] + [f"t-{i},message {i}" for i in range(tasks)]
        result = parse_csv("\n".join(lines) + "\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.store.assign_batch(batch_id, [self.sara["id"], self.omar["id"]], tasks)
        if not finals:
            return
        for labeler in (self.sara, self.omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                if assignment["batch_id"] == batch_id:
                    self.store.submit(assignment["id"], [{"label": "positive"}])

    def test_median_batch_finals_everywhere(self) -> None:
        month = self.store.month("2000-01-01", "2100-01-01")
        self.assertEqual(
            sorted(b["final_total"] for b in month["batches"]), [0, 1, 3, 6]
        )
        self.assertEqual(month["totals"]["final_total"], 10)
        self.assertEqual(month["median_batch_finals"], 2.0)
        status, page = self.day.get(f"/month?{PERIOD}")
        self.assertEqual(status, 200)
        self.assertIn("Median finals per batch: 2.00", page)
        status, sheet = self.day.get(f"/month/print?{PERIOD}")
        self.assertEqual(status, 200)
        self.assertIn("Median finals per batch: 2.00", sheet)
        status, raw = self.day.get(f"/month.csv?{PERIOD}")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertTrue(rows)
        for row in rows:
            self.assertEqual(row["median_batch_finals"], "2.00")
        status, report = self.day.get(f"/month/report.md?{PERIOD}")
        self.assertEqual(status, 200)
        self.assertIn("Median finals per batch: 2.00", report)
        status, raw_json = self.day.get(f"/month/report.json?{PERIOD}")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(raw_json)["median_batch_finals"], 2.0)

        self._batch("Ten finals", 10)
        month = self.store.month("2000-01-01", "2100-01-01")
        self.assertEqual(month["median_batch_finals"], 3.0)
        status, page = self.day.get(f"/month?{PERIOD}")
        self.assertEqual(status, 200)
        self.assertIn("Median finals per batch: 3.00", page)

    def test_empty_period_median_undefined(self) -> None:
        month = self.store.month("1990-01-01", "1990-01-31")
        self.assertIsNone(month["median_batch_finals"])
        status, raw = self.day.get("/month.csv?start=1990-01-01&end=1990-01-31")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["median_batch_finals"], "")
        status, report = self.day.get(
            "/month/report.md?start=1990-01-01&end=1990-01-31"
        )
        self.assertEqual(status, 200)
        self.assertIn("Median finals per batch: undefined", report)


if __name__ == "__main__":
    unittest.main()
