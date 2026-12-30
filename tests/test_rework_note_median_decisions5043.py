"""Median rework-note decisions per batch beside the register.

Hand-calculated first: Alpha5043 records 3 rework-note edits,
Beta5043 records 1, Gamma5043 records 2, and a quiet batch
records none and stays outside. Counts sorted 1/2/3, so the
median is 2.00 beside Decisions 6 on the printable register
and every CSV row. Adding Delta5043 with 4 edits makes counts
1/2/3/4, median (2+3)/2 = 2.50 beside Decisions 10. An empty
register is undefined, never 0, and its CSV is the header only,
new column last. Every edit is by Lead5043 alone, so the
per-actor median is the single count: 6.00, then 10.00
after Delta5043.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.importers import parse_csv
from labelward.pages.all_rework_note_decisions_print import (
    median_rework_note_decisions_per_batch,
)
from labelward.store import Store
from labelward.store_admin_types import ReworkNoteDecisionRow4038
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def make_batch(store: Store, name: str) -> dict[str, int]:
    result = parse_csv("id,text\nt-1,one\nt-2,two\nt-3,three\nt-4,four\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    assert isinstance(batch_id, int)
    labeler, _ = store.add_labeler(f"Labeler-{name}")
    store.assign_batch(batch_id, [labeler["id"]], 0)
    return {
        assignment["external_id"]: int(assignment["id"])
        for assignment in store.assignments_for_labeler(labeler["id"])
        if assignment["batch_id"] == batch_id
    }


def record_edits(store: Store, assignments: dict[str, int], count: int) -> None:
    for index in range(1, count + 1):
        assignment_id = assignments[f"t-{index}"]
        store.submit(
            assignment_id,
            [{"label": "positive", "bbox": None, "coord": None}],
        )
        store.request_rework(assignment_id, f"note {index}", "Lead5043")
        store.edit_rework_note(assignment_id, f"clearer note {index}", "Lead5043")


class ReworkNoteMedianDecisions5043Test(unittest.TestCase):
    def test_median_unit_counts(self) -> None:
        def entries(
            counts: dict[str, int],
        ) -> list[ReworkNoteDecisionRow4038]:
            return [
                {
                    "batch_name": name,
                    "detail": "",
                    "actor": "",
                    "created_at": "",
                }
                for name, count in counts.items()
                for _ in range(count)
            ]

        self.assertEqual(
            median_rework_note_decisions_per_batch(
                entries({"Alpha5043": 3, "Beta5043": 1, "Gamma5043": 2})
            ),
            Fraction(2),
        )
        self.assertEqual(
            median_rework_note_decisions_per_batch(
                entries({"Alpha5043": 1, "Beta5043": 4})
            ),
            Fraction(5, 2),
        )
        self.assertIsNone(median_rework_note_decisions_per_batch([]))

    def test_median_beside_register_counts_print_and_csv(self) -> None:
        day = HttpDay()
        try:
            store = day.store
            record_edits(store, make_batch(store, "Alpha5043"), 3)
            record_edits(store, make_batch(store, "Beta5043"), 1)
            record_edits(store, make_batch(store, "Gamma5043"), 2)
            make_batch(store, "Quiet5043")

            status, sheet = day.get("/rework-note-decisions/print")
            self.assertEqual(status, 200)
            self.assertIn("Decisions 6", sheet)
            self.assertIn("Median rework-note decisions per batch: 2.00", sheet)
            self.assertIn(
                "Median rework-note decisions per actor across batches: 6.00",
                sheet,
            )

            status, raw = day.get("/rework-note-decisions.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(
                rows[0],
                [
                    "batch",
                    "detail",
                    "by",
                    "when",
                    "median_rework_note_decisions_per_batch",
                    "median_all_rework_note_decisions_per_actor",
                ],
            )
            self.assertEqual(len(rows), 1 + 6)
            self.assertEqual([row[4] for row in rows[1:]], ["2.00"] * 6)
            self.assertEqual([row[5] for row in rows[1:]], ["6.00"] * 6)

            record_edits(store, make_batch(store, "Delta5043"), 4)

            status, sheet = day.get("/rework-note-decisions/print")
            self.assertEqual(status, 200)
            self.assertIn("Decisions 10", sheet)
            self.assertIn("Median rework-note decisions per batch: 2.50", sheet)
            self.assertIn(
                "Median rework-note decisions per actor across batches: 10.00",
                sheet,
            )
            status, raw = day.get("/rework-note-decisions.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(len(rows), 1 + 10)
            self.assertEqual([row[4] for row in rows[1:]], ["2.50"] * 10)
            self.assertEqual([row[5] for row in rows[1:]], ["10.00"] * 10)
        finally:
            day.close()

    def test_empty_register_undefined_header_only(self) -> None:
        empty = HttpDay()
        try:
            status, sheet = empty.get("/rework-note-decisions/print")
            self.assertEqual(status, 200)
            self.assertIn("Decisions 0", sheet)
            self.assertIn(
                "Median rework-note decisions per batch: undefined",
                sheet,
            )
            status, raw = empty.get("/rework-note-decisions.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(
                rows,
                [
                    [
                        "batch",
                        "detail",
                        "by",
                        "when",
                        "median_rework_note_decisions_per_batch",
                        "median_all_rework_note_decisions_per_actor",
                    ]
                ],
            )
        finally:
            empty.close()


if __name__ == "__main__":
    unittest.main()
