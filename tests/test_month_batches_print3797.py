"""Printable month batches sheet and CSV.

Hand-calculated first: batch "=Alpha <3797>" 3 tasks, batch
"Plain3797" 2 tasks, nothing labeled. Batches 2; Alpha imported 3
= delivered 0 + excluded 0 + unlabeled 3, finals 0, delivery versions 0,
send-backs 0 sent, 0 reworked, 0 open; Plain imported 2,
unlabeled 2. Totals imported 5, unlabeled 5. Markup escaped on
the sheet, CSV formula cells escaped, period dates on every CSV
row. An empty period names Batches 0 with a header-only CSV, and
no chosen period is refused by name. Both read the same
store.month batch rows as the Month screen; month corrections
and month projects already print as their own sheets.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]
PERIOD = "start=2000-01-01&end=2100-01-01"


class MonthBatchesPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.import_batch("=Alpha <3797>", 3)
        self.import_batch("Plain3797", 2)

    def tearDown(self) -> None:
        self.day.close()

    def import_batch(self, name: str, tasks: int) -> None:
        text = "id,text\n" + "".join(f"t-{n},task {n}\n" for n in range(1, tasks + 1))
        result = parse_csv(text, LABELS)
        self.assertEqual(result["errors"], [])
        batch_id, _ = self.store.create_batch_from_import(
            name,
            "classification",
            LABELS,
            "csv",
            result,
            project_answer="none",
            project_actor="Lead3797",
        )
        self.assertIsNotNone(batch_id)

    def test_printable_month_batches_same_rows_as_screen(self) -> None:
        day = self.day
        status, page = day.get(f"/month?{PERIOD}")
        self.assertEqual(status, 200)
        self.assertIn("=Alpha &lt;3797&gt;", page)
        self.assertIn("/month/batches/print", page)
        self.assertIn("/month/batches.csv", page)

        status, sheet = day.get(f"/month/batches/print?{PERIOD}")
        self.assertEqual(status, 200)
        self.assertIn("Printable month batches", sheet)
        for text in (
            "Batches 2",
            "=Alpha &lt;3797&gt;",
            "Plain3797",
            "Imported 5",
            "unlabeled 5",
            "0 sent, 0 reworked, 0 open",
        ):
            self.assertIn(text, sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by / date", sheet)
        self.assertIn("Reviewed by / date", sheet)

        status, raw = day.get(f"/month/batches.csv?{PERIOD}")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 3)
        header = rows[0]
        by_name = {row[header.index("batch")]: row for row in rows[1:]}
        alpha = by_name["'=Alpha <3797>"]
        self.assertEqual(alpha[header.index("start")], "2000-01-01")
        self.assertEqual(alpha[header.index("end")], "2100-01-01")
        self.assertEqual(alpha[header.index("type")], "classification")
        self.assertEqual(alpha[header.index("imported")], "3")
        self.assertEqual(alpha[header.index("delivered")], "0")
        self.assertEqual(alpha[header.index("excluded")], "0")
        self.assertEqual(alpha[header.index("unlabeled")], "3")
        self.assertEqual(alpha[header.index("finals")], "0")
        self.assertEqual(alpha[header.index("delivery_versions")], "0")
        self.assertEqual(alpha[header.index("send_backs_sent")], "0")
        self.assertEqual(alpha[header.index("send_backs_reworked")], "0")
        self.assertEqual(alpha[header.index("send_backs_open")], "0")
        plain = by_name["Plain3797"]
        self.assertEqual(plain[header.index("imported")], "2")
        self.assertEqual(plain[header.index("unlabeled")], "2")

    def test_empty_named_and_no_period_refused(self) -> None:
        day = self.day
        empty = "start=1990-01-01&end=1990-12-31"
        status, sheet = day.get(f"/month/batches/print?{empty}")
        self.assertEqual(status, 200)
        self.assertIn("Batches 0", sheet)
        self.assertIn("No batches created in this period.", sheet)
        status, raw = day.get(f"/month/batches.csv?{empty}")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)
        for path in ("/month/batches/print", "/month/batches.csv"):
            status, body = day.get(path)
            self.assertEqual(status, 400, path)
            self.assertIn("no period is assumed", body)


if __name__ == "__main__":
    unittest.main()
