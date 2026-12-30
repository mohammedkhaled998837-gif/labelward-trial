"""Printable all-batch final corrections register and CSV.

Hand-calculated first: build_main delivers main (6 tasks) and
companion (2 tasks) with no corrections, so the register is
Corrections 0 named empty and its CSV header only. Correct main
task 3 negative -> positive by "=Lead <3989>" with fact
"Refund <3989> landed."; correct main task 4 negative -> neutral
by Mona3989, then withdraw it by Karim3989 ("Wrong <3989>
order."); correct companion task 1 positive -> negative by
Dana3989. The register is Corrections 3 = current 2 + withdrawn
1, newest first Dana3989 / withdrawn task 4 / =Lead <3989>, each
row naming its batch as recorded now. Markup is escaped and the
CSV formula cell is escaped.
"""

import csv
import io
import unittest

from labelward import exporters
from tests.http_helper import HttpDay
from tests.test_final_correction import ann, build_main, items


class AllFinalCorrectionsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.main, self.companion, self.by_id, _ = build_main(self.store)

    def tearDown(self) -> None:
        self.day.close()

    def test_register_across_batches(self) -> None:
        status, sheet = self.day.get("/final-corrections/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable final corrections across batches", sheet)
        self.assertIn("Corrections 0", sheet)
        self.assertIn("No delivered final has been corrected", sheet)
        self.assertNotIn("<form", sheet)
        status, raw = self.day.get("/final-corrections.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)

        exporters.correct_final(
            self.store,
            self.by_id["3"]["id"],
            ann("positive"),
            "Refund <3989> landed.",
            "Promise did land.",
            "=Lead <3989>",
        )
        second = exporters.correct_final(
            self.store,
            self.by_id["4"]["id"],
            ann("neutral"),
            "Customer clarified tone.",
            "Not a complaint.",
            "Mona3989",
        )
        exporters.withdraw_final_correction(
            self.store, second["id"], "Wrong <3989> order.", "Karim3989"
        )
        companion_items = items(self.store, self.companion)
        exporters.correct_final(
            self.store,
            companion_items["1"]["id"],
            ann("negative"),
            "Chargeback confirmed.",
            "Payment reversed.",
            "Dana3989",
        )

        status, page = self.day.get(f"/batch/{self.main}")
        self.assertEqual(status, 200)
        self.assertIn("/final-corrections/print", page)
        self.assertIn("/final-corrections.csv", page)

        status, sheet = self.day.get("/final-corrections/print")
        self.assertEqual(status, 200)
        self.assertIn("Corrections 3", sheet)
        self.assertIn("current 2", sheet)
        self.assertIn("withdrawn 1", sheet)
        self.assertIn("Correction main", sheet)
        self.assertIn("Correction companion", sheet)
        self.assertIn("=Lead &lt;3989&gt;", sheet)
        self.assertIn("Refund &lt;3989&gt; landed.", sheet)
        self.assertIn("Wrong &lt;3989&gt; order.", sheet)
        self.assertIn("Dana3989", sheet)
        self.assertNotIn("=Lead <3989>", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by / date", sheet)
        self.assertLess(sheet.index("Dana3989"), sheet.index("Mona3989"))
        self.assertLess(sheet.index("Mona3989"), sheet.index("=Lead"))

        status, raw = self.day.get("/final-corrections.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 4)
        header = rows[0]
        for column in (
            "batch",
            "external_id",
            "previous_label",
            "new_label",
            "status",
            "corrected_by",
            "withdrawn_by",
        ):
            self.assertIn(column, header)
        first, withdrawn, third = rows[1], rows[2], rows[3]
        self.assertEqual(first[header.index("batch")], "Correction companion")
        self.assertEqual(first[header.index("external_id")], "1")
        self.assertEqual(first[header.index("previous_label")], "positive")
        self.assertEqual(first[header.index("new_label")], "negative")
        self.assertEqual(first[header.index("status")], "current")
        self.assertEqual(first[header.index("corrected_by")], "Dana3989")
        self.assertEqual(withdrawn[header.index("batch")], "Correction main")
        self.assertEqual(withdrawn[header.index("status")], "withdrawn")
        self.assertEqual(withdrawn[header.index("withdrawn_by")], "Karim3989")
        self.assertEqual(third[header.index("corrected_by")], "'=Lead <3989>")


if __name__ == "__main__":
    unittest.main()
