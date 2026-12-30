"""Printable month corrections sheet and CSV.

Hand-calculated first (build_main: finals positive 2 / negative 3 /
neutral 1, delivery v1 frozen): correct task 3 negative -> positive
by "=Lead <3743>" (current, v1 -> v2); correct task 4 negative ->
neutral (v2 -> v3), then withdraw it ("Wrong <order>."). So the
period register carries corrections 2 = current 1 + withdrawn 1.
With the companion batch (finals positive 1, negative 1) now
finals positive 4, negative 3, neutral 1; then (before the
active correction) positive 3, negative 4, neutral 1; delta
positive +1, negative -1, neutral 0. Markup escaped on the sheet,
CSV formula cells escaped, period dates on every CSV row. An
empty period names corrections 0 with a header-only CSV, and no
chosen period is refused by name. Both read the same
store.month corrections as the Month screen section; the printable
month sheet and month CSV carry totals, not this register.
"""

import csv
import io
import unittest

from labelward import exporters
from tests.http_helper import HttpDay
from tests.test_final_correction import ann, build_main

PERIOD = "start=2000-01-01&end=2100-01-01"


class MonthCorrectionsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.main, self.companion, self.by_id, _v1 = build_main(self.store)
        exporters.correct_final(
            self.store,
            self.by_id["3"]["id"],
            ann("positive"),
            "Refund <landed> confirmed.",
            "Promise did land.",
            "=Lead <3743>",
        )
        second = exporters.correct_final(
            self.store,
            self.by_id["4"]["id"],
            ann("neutral"),
            "Customer clarified tone.",
            "Not a complaint.",
            "Lead3743",
        )
        exporters.withdraw_final_correction(
            self.store, second["id"], "Wrong <order>.", "Lead3743"
        )

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_month_corrections_same_rows_as_screen(self) -> None:
        day = self.day
        status, page = day.get(f"/month?{PERIOD}")
        self.assertEqual(status, 200)
        self.assertIn("Corrections to delivered finals", page)
        self.assertIn("/month/corrections/print", page)
        self.assertIn("/month/corrections.csv", page)

        status, sheet = day.get(f"/month/corrections/print?{PERIOD}")
        self.assertEqual(status, 200)
        self.assertIn("Printable month corrections", sheet)
        for text in (
            "Corrections 2",
            "current 1",
            "withdrawn 1",
            "positive 3 -&gt; 4 (+1)",
            "negative 4 -&gt; 3 (-1)",
            "neutral 1 -&gt; 1 (+0)",
            "=Lead &lt;3743&gt;",
            "Refund &lt;landed&gt; confirmed.",
            "Wrong &lt;order&gt;.",
        ):
            self.assertIn(text, sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by / date", sheet)
        self.assertIn("Reviewed by / date", sheet)

        status, raw = day.get(f"/month/corrections.csv?{PERIOD}")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 3)
        header, first, second = rows
        by_task = {row[header.index("external_id")]: row for row in (first, second)}
        task3 = by_task["3"]
        self.assertEqual(task3[header.index("start")], "2000-01-01")
        self.assertEqual(task3[header.index("end")], "2100-01-01")
        self.assertEqual(task3[header.index("previous_label")], "negative")
        self.assertEqual(task3[header.index("new_label")], "positive")
        self.assertEqual(task3[header.index("previous_version_no")], "1")
        self.assertEqual(task3[header.index("version_no")], "2")
        self.assertEqual(task3[header.index("status")], "current")
        self.assertEqual(task3[header.index("corrected_by")], "'=Lead <3743>")
        task4 = by_task["4"]
        self.assertEqual(task4[header.index("status")], "withdrawn")
        self.assertEqual(task4[header.index("withdraw_reason")], "Wrong <order>.")

    def test_empty_named_and_no_period_refused(self) -> None:
        day = self.day
        empty = "start=1990-01-01&end=1990-12-31"
        status, sheet = day.get(f"/month/corrections/print?{empty}")
        self.assertEqual(status, 200)
        self.assertIn("Corrections 0", sheet)
        self.assertIn("No delivered final was corrected", sheet)
        status, raw = day.get(f"/month/corrections.csv?{empty}")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)
        for path in ("/month/corrections/print", "/month/corrections.csv"):
            status, body = day.get(path)
            self.assertEqual(status, 400, path)
            self.assertIn("no period is assumed", body)


if __name__ == "__main__":
    unittest.main()
