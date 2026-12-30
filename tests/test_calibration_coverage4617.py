"""Calibration task coverage, hand-calculated first (sheet 4617).

Six tasks t-1..t-6. Before any entry, 0 of 6 tasks have been
discussed: 0.00%, a real zero. Standing entries then discuss t-1
and t-2 in CAL-1, and t-1 again plus t-3 in CAL-2; a t-4 entry is
withdrawn. Distinct standing tasks are {t-1, t-2, t-3} = 3 of 6
= 50.00% — t-1 counts once however many sessions discussed it and
the withdrawn t-4 entry does not count. Withdrawing t-3 leaves
2 of 6 = 33.33%. A batch with no tasks has undefined coverage,
never an invented 0. No coverage target is set anywhere.
"""

import csv
import io
import unittest

from labelward.calibration import calibration_report
from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class CalibrationCoverageTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        text = "id,text\n" + "".join(f"t-{n},task {n}\n" for n in range(1, 7))
        result = parse_csv(text, LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "calibration-coverage-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        self.items = {
            row["external_id"]: row["id"] for row in self.store.list_items(batch_id)
        }

    def tearDown(self) -> None:
        self.day.close()

    def add(self, external: str, outcome: str, ref: str, label: str = "") -> int:
        return int(
            self.store.add_calibration_entry(
                self.batch_id,
                ref,
                "2027-01-15",
                "Mona",
                self.items[external],
                outcome,
                label or None,
                f"discussed {external} against the guideline",
                "QA lead",
            )
        )

    def test_coverage_screen_print_csv(self) -> None:
        store, day, batch_id = self.store, self.day, self.batch_id

        empty = store.calibration(batch_id)
        self.assertEqual(empty["tasks_discussed"], 0)
        self.assertEqual(empty["batch_tasks"], 6)
        self.assertEqual(str(empty["percent_tasks_discussed"]), "0.00")
        self.assertIsNone(calibration_report([], 0)["percent_tasks_discussed"])

        self.add("t-1", "consensus", "CAL-1", "positive")
        self.add("t-2", "discussing", "CAL-1")
        self.add("t-1", "discussing", "CAL-2")
        t3 = self.add("t-3", "consensus", "CAL-2", "negative")
        t4 = self.add("t-4", "consensus", "CAL-2", "positive")
        store.withdraw_calibration_entry(batch_id, t4, "wrong session", "QA lead")

        report = store.calibration(batch_id)
        self.assertEqual(report["tasks_discussed"], 3)
        self.assertEqual(report["batch_tasks"], 6)
        self.assertEqual(str(report["percent_tasks_discussed"]), "50.00")

        status, page = day.get(f"/batch/{batch_id}/calibration")
        self.assertEqual(status, 200)
        self.assertIn("discussed 3 of 6 task(s)", page)
        self.assertIn("50.00%", page)
        status, printed = day.get(f"/batch/{batch_id}/calibration/print")
        self.assertEqual(status, 200)
        self.assertIn("Tasks discussed in calibration", printed)
        self.assertIn("3 of 6 (50.00%)", printed)

        status, raw = day.get(f"/batch/{batch_id}/calibration.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertTrue(rows)
        for row in rows:
            self.assertEqual(row["tasks_discussed"], "3")
            self.assertEqual(row["batch_tasks"], "6")
            self.assertEqual(row["percent_tasks_discussed"], "50.00")

        store.withdraw_calibration_entry(batch_id, t3, "wrong session", "QA lead")
        report = store.calibration(batch_id)
        self.assertEqual(report["tasks_discussed"], 2)
        self.assertEqual(str(report["percent_tasks_discussed"]), "33.33")


if __name__ == "__main__":
    unittest.main()
