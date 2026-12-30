"""Printable labeler load sheet: same report, clean page.

Hand-calculated first (fixture shape of the load screen test):
- Sara: batch A 6 tasks, 3 submitted, 1 sent back (pending 3,
  rework 1, submitted 2); batch C 2 pending. Open 6.
- Omar: batch B 4 tasks, 1 submitted: pending 3, open 3.
- =Mona: no assignments, open 0.
- Batch D archived with Omar's 2 assignments still pending:
  archived open 2 named beside the totals, never in load.
- Capacities Sara=5, Omar=3: Sara 120.00% over, headroom -1;
  Omar 100.00% at capacity, headroom 0; =Mona no capacity
  declared, utilization undefined. Totals open 9, declared
  capacity 8, headroom -1, 1 over.
The printed sheet carries exactly those numbers, no form, and
refuses by name without declared capacities, like the CSV.
"""

import csv
import io
import unittest
from urllib.parse import urlencode

from labelward.import_csv import parse_csv
from labelward.store_batches_labelers import LabelerRow
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class LabelerLoadPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.sara, _ = self.store.add_labeler("Sara")
        self.omar, _ = self.store.add_labeler("Omar")
        self.store.add_labeler("=Mona")
        batch_a = self._batch("batch-a", 6, [self.sara])
        mine = self._mine(batch_a, self.sara)
        for assignment in mine[:3]:
            self._submit(assignment["id"])
        self.store.request_rework(mine[0]["id"], "redo this one", "QA lead")
        batch_b = self._batch("batch-b", 4, [self.omar])
        self._submit(self._mine(batch_b, self.omar)[0]["id"])
        self._batch("batch-c", 2, [self.sara])
        batch_d = self._batch("batch-d", 2, [self.omar])
        for assignment in self._mine(batch_d, self.omar):
            self.store.exclude_item(
                assignment["item_id"], "client withdrew these", "QA lead"
            )
        self.store.archive_batch(batch_d, "QA lead", "finished and filed")

    def tearDown(self) -> None:
        self.day.close()

    def _batch(
        self, name: str, tasks: int, labelers: list[LabelerRow], overlap: int = 0
    ) -> int:
        lines = ["id,text"] + [f"{name}-{i},message {i}" for i in range(tasks)]
        result = parse_csv("\n".join(lines) + "\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.store.assign_batch(batch_id, [row["id"] for row in labelers], overlap)
        return batch_id

    def _mine(self, batch_id: int, labeler: LabelerRow) -> list[dict[str, int]]:
        return [
            a
            for a in self.store.assignments_for_labeler(labeler["id"])
            if a["batch_id"] == batch_id
        ]

    def _submit(self, assignment_id: int) -> None:
        self.store.submit(
            assignment_id,
            [{"label": "positive", "bbox": None, "coord": None}],
        )

    def test_printable_sheet_same_numbers_no_form(self) -> None:
        day = self.day
        query = urlencode({"capacities": "Sara=5\nOmar=3"})
        status, page = day.get(f"/labeler-load?{query}")
        self.assertEqual(status, 200)
        self.assertIn("Printable labeler load", page)
        self.assertIn(f"/labeler-load/print?{query}", page)

        status, sheet = day.get(f"/labeler-load/print?{query}")
        self.assertEqual(status, 200)
        for text in (
            "Labeler load",
            "Sara",
            "120.00",
            "over",
            "Omar",
            "100.00",
            "at capacity",
            "=Mona",
            "no capacity declared",
            "undefined",
            "9 open assignments",
            "declared capacity 8",
            "headroom -1",
            "1 over",
            "archived batches: 2",
            "Prepared by / date",
            "Reviewed by / date",
            "@media print",
        ):
            self.assertIn(text, sheet)
        for absent in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(absent, sheet)

        # Same numbers as the CSV of the same declared capacities.
        status, raw, _ = day.request("GET", f"/labeler-load.csv?{query}")
        self.assertEqual(status, 200)
        rows_csv = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
        by_name = {row[0]: row for row in rows_csv[1:]}
        self.assertEqual(
            by_name["Sara"],
            ["Sara", "5", "1", "6", "5", "-1", "120.00", "66.67", "3.00", "over"],
        )
        self.assertEqual(by_name["'=Mona"][6], "undefined")

    def test_print_without_capacities_refuses_by_name(self) -> None:
        status, raw, _ = self.day.request("GET", "/labeler-load/print")
        self.assertEqual(status, 400)
        self.assertIn("no default", raw.decode("utf-8"))
        query = urlencode({"capacities": "Nobody=5"})
        status, raw, _ = self.day.request("GET", f"/labeler-load/print?{query}")
        self.assertEqual(status, 400)
        self.assertIn("not a labeler", raw.decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
