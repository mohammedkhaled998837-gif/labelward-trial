"""Printable month labelers sheet and CSV.

Hand-calculated first: "=Sara <3789>" and Omar3789 double-label
2 tasks (overlap 2). Sara submits both positive; Omar submits
t-0 positive and t-1 negative, so t-0 is an agreed final and t-1
has no final. Each labeler: batches 1, assignments 2, submitted
2, match final (original and current) 1/1, cancelled 0,
send-backs 0 sent / 0 reworked / 0 open. Markup escaped on the
sheet, CSV formula cell escaped, period dates on every CSV row.
An empty period names Labelers 0 with a header-only CSV, and no
chosen period is refused by name. Both read the same
store.month per_labeler rows as the Month screen Labelers
section; corrections and projects already print as own sheets.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]
PERIOD = "start=2000-01-01&end=2100-01-01"


class MonthLabelersPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        sara, _ = self.store.add_labeler("=Sara <3789>")
        omar, _ = self.store.add_labeler("Omar3789")
        result = parse_csv("id,text\nt-0,first\nt-1,second\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "Month labelers 3789", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.store.assign_batch(batch_id, [sara["id"], omar["id"]], 2)
        for assignment in self.store.assignments_for_labeler(sara["id"]):
            self.store.submit(assignment["id"], [{"label": "positive"}])
        for assignment in self.store.assignments_for_labeler(omar["id"]):
            label = "positive" if assignment["external_id"] == "t-0" else "negative"
            self.store.submit(assignment["id"], [{"label": label}])

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_month_labelers_same_rows_as_screen(self) -> None:
        day = self.day
        status, page = day.get(f"/month?{PERIOD}")
        self.assertEqual(status, 200)
        self.assertIn("Labelers", page)
        self.assertIn("=Sara &lt;3789&gt;", page)
        self.assertIn("/month/labelers/print", page)
        self.assertIn("/month/labelers.csv", page)

        status, sheet = day.get(f"/month/labelers/print?{PERIOD}")
        self.assertEqual(status, 200)
        self.assertIn("Printable month labelers", sheet)
        for text in ("Labelers 2", "=Sara &lt;3789&gt;", "Omar3789", "1/1"):
            self.assertIn(text, sheet)
        # Both labelers carry 2 assignments: median 2.00 by hand.
        self.assertIn("Median month assignments per labeler: 2.00", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by / date", sheet)
        self.assertIn("Reviewed by / date", sheet)

        status, raw = day.get(f"/month/labelers.csv?{PERIOD}")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 3)
        header = rows[0]
        by_name = {row[header.index("labeler")]: row for row in rows[1:]}
        for name in ("'=Sara <3789>", "Omar3789"):
            row = by_name[name]
            self.assertEqual(row[header.index("start")], "2000-01-01")
            self.assertEqual(row[header.index("end")], "2100-01-01")
            self.assertEqual(row[header.index("batches")], "1")
            self.assertEqual(row[header.index("assignments")], "2")
            self.assertEqual(row[header.index("submitted")], "2")
            self.assertEqual(row[header.index("matched_final_original")], "1")
            self.assertEqual(row[header.index("compared_final_original")], "1")
            self.assertEqual(row[header.index("matched_final")], "1")
            self.assertEqual(row[header.index("compared_final")], "1")
            self.assertEqual(row[header.index("cancelled")], "0")
            self.assertEqual(row[header.index("rework_sent_back")], "0")
            self.assertEqual(row[header.index("rework_still_open")], "0")
            self.assertEqual(
                row[header.index("median_month_assignments_per_labeler")], "2.00"
            )

    def test_empty_named_and_no_period_refused(self) -> None:
        day = self.day
        empty = "start=1990-01-01&end=1990-12-31"
        status, sheet = day.get(f"/month/labelers/print?{empty}")
        self.assertEqual(status, 200)
        self.assertIn("Labelers 0", sheet)
        self.assertIn("Median month assignments per labeler: undefined", sheet)
        self.assertIn("No labeler worked in this period", sheet)
        status, raw = day.get(f"/month/labelers.csv?{empty}")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1)
        self.assertEqual(len(rows[0]), 17)
        self.assertEqual(rows[0][-1], "median_month_assignments_per_labeler")
        for path in ("/month/labelers/print", "/month/labelers.csv"):
            status, body = day.get(path)
            self.assertEqual(status, 400, path)
            self.assertIn("no period is assumed", body)


if __name__ == "__main__":
    unittest.main()
