"""Month delivery count names what it counts (workday defect D1).

Hand example first: one batch, 2 tasks, one labeler, both singles
accepted, then the batch is delivered twice with no change in
between: final CSV and quality report. That is 2 delivery files
recorded (the batch deliveries list shows 2 rows) but only 1
delivery version, because the second file joins the current
version. The month number is the version count (issued period
snapshots already call it "Deliveries (versions)"), so screen,
print, Markdown report and CSV must say versions, never files:
"Delivery versions recorded: 1" and a delivery_versions CSV column
holding 1 for the total and the batch row.
"""

import csv
import io
import unittest

from labelward import exporters
from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]
PERIOD = "start=2000-01-01&end=2100-01-01"


class MonthDeliveryVersionsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        sara, _ = self.store.add_labeler("Sara")
        lines = ["id,text", "t-0,first", "t-1,second"]
        result = parse_csv("\n".join(lines) + "\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "delivery-count", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        self.store.assign_batch(batch_id, [sara["id"]], 0)
        for assignment in self.store.assignments_for_labeler(sara["id"]):
            self.store.submit(assignment["id"], [{"label": "positive"}])
        self.store.accept_all_singles(batch_id, "QA lead", "Singles checked.")
        exporters.make_delivery(self.store, batch_id, "csv", created_by="QA lead")
        exporters.make_delivery(self.store, batch_id, "report", created_by="QA lead")

    def tearDown(self) -> None:
        self.day.close()

    def test_two_files_one_version_labelled_versions_everywhere(self) -> None:
        # What the user sees on the batch: 2 recorded delivery files.
        self.assertEqual(len(self.store.list_deliveries(self.batch_id)), 2)
        self.assertEqual(len(self.store.list_delivery_versions(self.batch_id)), 1)
        month = self.store.month("2000-01-01", "2100-01-01")
        self.assertEqual(month["totals"]["delivery_versions"], 1)
        self.assertEqual(month["batches"][0]["delivery_versions"], 1)

        for path in (f"/month?{PERIOD}", f"/month/print?{PERIOD}"):
            status, page = self.day.get(path)
            self.assertEqual(status, 200, path)
            self.assertIn("Delivery versions", page, path)
            self.assertNotIn("Delivery files recorded", page, path)
            self.assertIn("<th>Delivery versions</th>", page, path)

        status, report = self.day.get(f"/month/report.md?{PERIOD}")
        self.assertEqual(status, 200)
        self.assertIn("- Delivery versions recorded: 1", report)
        self.assertNotIn("Delivery files recorded", report)
        self.assertIn("delivery versions 1;", report)

        status, raw = self.day.get(f"/month.csv?{PERIOD}")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertEqual(rows[0]["delivery_versions"], "1")
        self.assertEqual(rows[1]["delivery_versions"], "1")


if __name__ == "__main__":
    unittest.main()
