"""Printable labeler workload sheet (sheet 3482).

Hand-calculated first, range 2027-02-01..2027-02-28:
- Aya: batch-x 5 assigned, 4 submitted = 80.0000%, 1 pending;
  batch-y 1 assigned, 0 submitted = 0.0000%, 1 pending.
  Total 6 assigned, 4 completed = 66.6667%, 2 pending.
- Bilal: batch-z 3 assigned, 3 submitted = 100.0000%.
- =Carmen: no assignments in range; percent undefined, never 0,
  and the CSV cell is formula-escaped.
- <Dalia>: 1 assigned, 0 submitted; markup escaped on the sheet.
Totals: 10 assigned, 7 completed, so overall completion by
hand is 7 / 10 = 70.0000%. Hand median labeler completion:
labelers with assignments are Aya 4/6 = 66.6667%, Bilal
3/3 = 100.0000% and <Dalia> 0/1 = 0.0000% (=Carmen has none
and stays out), sorted 0.0000, 66.6667, 100.0000, so the
middle value is 66.6667% over 3 labelers. The printable sheet reads the
same store report as the screen and CSV, carries no form, and
refuses by name without a declared range, like the CSV.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from labelward.store_batches_labelers import LabelerRow
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]
RANGE = "from=2027-02-01&to=2027-02-28"


class WorkloadPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        aya, _ = self.store.add_labeler("Aya")
        bilal, _ = self.store.add_labeler("Bilal")
        self.store.add_labeler("=Carmen")
        dalia, _ = self.store.add_labeler("<Dalia>")
        self._batch("batch-x", 5, aya, 4, "2027-02-03")
        self._batch("batch-y", 1, aya, 0, "2027-02-10")
        self._batch("batch-z", 3, bilal, 3, "2027-02-12")
        self._batch("batch-w", 1, dalia, 0, "2027-02-15")

    def _batch(
        self, name: str, tasks: int, labeler: LabelerRow, done: int, when: str
    ) -> None:
        lines = ["id,text"] + [f"{name}-{i},message {i}" for i in range(tasks)]
        result = parse_csv("\n".join(lines) + "\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.store.assign_batch(batch_id, [labeler["id"]], 0)
        mine = [
            a
            for a in self.store.assignments_for_labeler(labeler["id"])
            if a["batch_id"] == batch_id
        ]
        for assignment in mine[:done]:
            self.store.submit(
                assignment["id"],
                [{"label": "positive", "bbox": None, "coord": None}],
            )
        with self.store.db:
            self.store.db.execute(
                "UPDATE assignments SET created_at = ? WHERE batch_id = ?",
                (f"{when}T09:00:00+00:00", batch_id),
            )

    def tearDown(self) -> None:
        self.day.close()

    def test_print_sheet_matches_hand_calc(self) -> None:
        status, page = self.day.get(f"/workload?{RANGE}")
        self.assertEqual(status, 200)
        self.assertIn(f"/workload/print?{RANGE}", page)

        status, sheet = self.day.get(f"/workload/print?{RANGE}")
        self.assertEqual(status, 200)
        for text in (
            "2027-02-01",
            "2027-02-28",
            "10 assigned",
            "7 completed",
            # Hand: overall 7/10 = 70.0000%; median of sorted
            # per-labeler percents 0.0000, 66.6667, 100.0000
            # is the middle 66.6667 over 3 labelers.
            "overall completion 70.0000%",
            "median labeler completion 66.6667% over 3",
            "Aya",
            "66.6667",
            "batch-x",
            "80.0000",
            "batch-y",
            "0.0000",
            "Bilal",
            "100.0000",
            "=Carmen",
            "undefined",
            "&lt;Dalia&gt;",
            "Prepared by",
            "Reviewed by",
            "@media print",
        ):
            self.assertIn(text, sheet)
        self.assertNotIn("<Dalia>", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)

        status, raw, _ = self.day.request("GET", f"/workload.csv?{RANGE}")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
        self.assertIn(
            [
                "2027-02-01",
                "2027-02-28",
                "Aya",
                "all batches",
                "6",
                "4",
                "2",
                "0",
                "0",
                "66.6667",
                # Hand summary on every row: overall
                # 7/10 = 70.0000, median labeler completion
                # 66.6667 (middle of 0.0000, 66.6667,
                # 100.0000), over 3 labelers.
                "70.0000",
                "66.6667",
                "3",
            ],
            rows,
        )
        self.assertIn(
            [
                "2027-02-01",
                "2027-02-28",
                "'=Carmen",
                "all batches",
                "0",
                "0",
                "0",
                "0",
                "0",
                "undefined",
                "70.0000",
                "66.6667",
                "3",
            ],
            rows,
        )

    def test_print_refuses_without_declared_range(self) -> None:
        status, raw, _ = self.day.request("GET", "/workload/print")
        self.assertEqual(status, 400)
        self.assertIn("declare", raw.decode())
        status, raw, _ = self.day.request(
            "GET", "/workload/print?from=2027-02-28&to=2027-02-01"
        )
        self.assertEqual(status, 400)
        self.assertIn("before", raw.decode())


if __name__ == "__main__":
    unittest.main()
