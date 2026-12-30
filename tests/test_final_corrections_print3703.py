"""Printable final-corrections sheet and CSV for one batch.

Hand-calculated first (build_main: 6 tasks, finals positive 2 /
negative 3 / neutral 1, delivery v1 frozen): correct task 3
negative -> positive by "=Lead <3703>" with fact "Refund <landed>
confirmed." makes v2 current; correct task 4 negative -> neutral
makes v3, then withdrawing it ("Wrong <order>.") marks it withdrawn
and v2 current again. So the sheet and CSV carry corrections 2,
current 1, withdrawn 1; task 3 version 1 -> 2, task 4 version
2 -> 3 withdrawn; markup escaped and the CSV formula cell escaped.
The companion batch was delivered with no corrections: corrections
0 named empty, header-only CSV. Both read the same
list_final_corrections rows as the batch screen's Final corrections
section.
"""

import csv
import io
import unittest

from labelward import exporters
from tests.http_helper import HttpDay
from tests.test_final_correction import ann, build_main


class FinalCorrectionsPrintTest(unittest.TestCase):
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
            "=Lead <3703>",
        )
        second = exporters.correct_final(
            self.store,
            self.by_id["4"]["id"],
            ann("neutral"),
            "Customer clarified tone.",
            "Not a complaint.",
            "Lead",
        )
        exporters.withdraw_final_correction(
            self.store, second["id"], "Wrong <order>.", "Lead"
        )

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_final_corrections_same_rows_as_screen(self) -> None:
        day = self.day
        status, page = day.get(f"/batch/{self.main}")
        self.assertEqual(status, 200)
        self.assertIn("Final corrections", page)
        self.assertIn(f"/batch/{self.main}/final-corrections/print", page)
        self.assertIn(f"/batch/{self.main}/final-corrections.csv", page)

        status, sheet = day.get(f"/batch/{self.main}/final-corrections/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable final corrections", sheet)
        for text in (
            "Corrections 2",
            "Median final corrections per actor: 1.00",
            "current 1",
            "withdrawn 1",
            "Correction main",
            "=Lead &lt;3703&gt;",
            "Refund &lt;landed&gt; confirmed.",
            "Wrong &lt;order&gt;.",
            "negative",
            "positive",
            "neutral",
        ):
            self.assertIn(text, sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by / date", sheet)
        self.assertIn("Reviewed by / date", sheet)

        status, raw = day.get(f"/batch/{self.main}/final-corrections.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0][-1], "median_final_corrections_per_actor")
        self.assertEqual([row[-1] for row in rows[1:]], ["1.00", "1.00"])
        header, first, second = rows
        self.assertIn("external_id", header)
        self.assertIn("status", header)
        by_task = {row[header.index("external_id")]: row for row in (first, second)}
        task3 = by_task["3"]
        self.assertEqual(task3[header.index("previous_label")], "negative")
        self.assertEqual(task3[header.index("new_label")], "positive")
        self.assertEqual(task3[header.index("previous_version_no")], "1")
        self.assertEqual(task3[header.index("version_no")], "2")
        self.assertEqual(task3[header.index("status")], "current")
        self.assertEqual(task3[header.index("corrected_by")], "'=Lead <3703>")
        task4 = by_task["4"]
        self.assertEqual(task4[header.index("previous_version_no")], "2")
        self.assertEqual(task4[header.index("version_no")], "3")
        self.assertEqual(task4[header.index("status")], "withdrawn")
        self.assertEqual(task4[header.index("withdraw_reason")], "Wrong <order>.")

    def test_empty_named_and_unknown_404(self) -> None:
        day = self.day
        status, sheet = day.get(f"/batch/{self.companion}/final-corrections/print")
        self.assertEqual(status, 200)
        self.assertIn("Corrections 0", sheet)
        self.assertIn("Median final corrections per actor: undefined", sheet)
        self.assertIn("No delivered final has been corrected", sheet)
        status, raw = day.get(f"/batch/{self.companion}/final-corrections.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)
        for path in (
            "/batch/999999/final-corrections/print",
            "/batch/999999/final-corrections.csv",
        ):
            status, _ = day.get(path)
            self.assertEqual(status, 404, path)


if __name__ == "__main__":
    unittest.main()
