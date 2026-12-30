"""Median unlabeled tasks per batch beside the month totals.

Hand-calculated first: four batches created in the chosen period
hold 0, 2, 5, and 9 unlabeled tasks (the zero batch's one task
is final by Sara and Omar agreeing; the others stay unlabeled),
sorted 0, 2, 5, 9, so the median is (2 + 5) / 2 = 3.50 beside
16 unlabeled in total, on screen, print, every CSV row, the
Markdown report, and JSON. A fifth batch with 3 unlabeled makes
the sorted counts 0, 2, 3, 5, 9 and the median 3.00. A period
with no batch has an undefined median, never 0, and no typical
unlabeled count is invented. Median definition: NIST/SEMATECH
e-Handbook 1.3.5.1.
"""

import csv
import io
import json
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]
PERIOD = "start=2000-01-01&end=2100-01-01"


class MonthMedianUnlabeledTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.sara, _ = self.store.add_labeler("Sara")
        self.omar, _ = self.store.add_labeler("Omar")
        self._batch("Zero unlabeled", 1, final=True)
        self._batch("Two unlabeled", 2)
        self._batch("Five unlabeled", 5)
        self._batch("Nine unlabeled", 9)

    def tearDown(self) -> None:
        self.day.close()

    def _batch(self, name: str, tasks: int, final: bool = False) -> None:
        lines = ["id,text"] + [f"t-{i},message {i}" for i in range(tasks)]
        result = parse_csv("\n".join(lines) + "\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.store.assign_batch(batch_id, [self.sara["id"], self.omar["id"]], tasks)
        if not final:
            return
        for labeler in (self.sara, self.omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                if assignment["batch_id"] == batch_id:
                    self.store.submit(assignment["id"], [{"label": "positive"}])

    def test_median_unlabeled_everywhere(self) -> None:
        month = self.store.month("2000-01-01", "2100-01-01")
        self.assertEqual(sorted(b["unlabeled"] for b in month["batches"]), [0, 2, 5, 9])
        self.assertEqual(month["totals"]["unlabeled"], 16)
        self.assertEqual(month["median_batch_unlabeled"], 3.5)
        status, page = self.day.get(f"/month?{PERIOD}")
        self.assertEqual(status, 200)
        self.assertIn("Median unlabeled per batch: 3.50", page)
        status, sheet = self.day.get(f"/month/print?{PERIOD}")
        self.assertEqual(status, 200)
        self.assertIn("Median unlabeled per batch: 3.50", sheet)
        status, batches_sheet = self.day.get(f"/month/batches/print?{PERIOD}")
        self.assertEqual(status, 200)
        self.assertIn("Median unlabeled per batch: 3.50", batches_sheet)
        status, raw = self.day.get(f"/month.csv?{PERIOD}")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertTrue(rows)
        for row in rows:
            self.assertEqual(row["median_batch_unlabeled"], "3.50")
        status, raw = self.day.get(f"/month/batches.csv?{PERIOD}")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertEqual(len(rows), 4)
        for row in rows:
            self.assertEqual(row["median_batch_unlabeled"], "3.50")
        status, report = self.day.get(f"/month/report.md?{PERIOD}")
        self.assertEqual(status, 200)
        self.assertIn("Median unlabeled per batch: 3.50", report)
        status, raw_json = self.day.get(f"/month/report.json?{PERIOD}")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(raw_json)["median_batch_unlabeled"], 3.5)

        self._batch("Three unlabeled", 3)
        month = self.store.month("2000-01-01", "2100-01-01")
        self.assertEqual(month["median_batch_unlabeled"], 3.0)
        status, page = self.day.get(f"/month?{PERIOD}")
        self.assertEqual(status, 200)
        self.assertIn("Median unlabeled per batch: 3.00", page)

    def test_empty_period_median_undefined(self) -> None:
        month = self.store.month("1990-01-01", "1990-01-31")
        self.assertIsNone(month["median_batch_unlabeled"])
        status, raw = self.day.get("/month.csv?start=1990-01-01&end=1990-01-31")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["median_batch_unlabeled"], "")
        status, report = self.day.get(
            "/month/report.md?start=1990-01-01&end=1990-01-31"
        )
        self.assertEqual(status, 200)
        self.assertIn("Median unlabeled per batch: undefined", report)


if __name__ == "__main__":
    unittest.main()
