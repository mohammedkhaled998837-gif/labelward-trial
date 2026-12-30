"""Median final corrections per actor across batches.

Hand-calculated first: Alpha5258 records 3 final corrections
across batches, Beta5258 1, Gamma5258 2. Counts sorted 1/2/3, so
the median is 2.00 beside Corrections 6 on the printable register
and every CSV row. Adding Delta5258 with 4 corrections gives
counts 1/2/3/4 and median (2+3)/2 = 2.50 beside Corrections 10.
An empty register is undefined, never 0, and its CSV is header
only. A correction with no recorded actor stays outside the
median in the unit rows.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward import exporters
from labelward.import_csv import parse_csv
from labelward.pages.all_final_corrections_print import (
    median_all_final_corrections_per_actor,
    median_all_final_corrections_per_actor_text,
)
from labelward.store_admin_types import AllFinalCorrectionRow
from tests.http_helper import HttpDay
from tests.test_final_correction import ann

LABELS = ["positive", "negative"]


def _row(corrected_by: str) -> AllFinalCorrectionRow:
    return {
        "id": 1,
        "batch_id": 1,
        "item_id": 1,
        "external_id": "t-1",
        "previous_provenance": None,
        "previous_label": "positive",
        "previous_reason": None,
        "previous_by": None,
        "previous_version_no": 1,
        "new_label": "negative",
        "new_fact": "fact",
        "reason": "reason",
        "corrected_by": corrected_by,
        "created_at": "2027-02-01",
        "recorded_date": None,
        "version_no": 2,
        "status": "current",
        "withdrawn_by": None,
        "withdrawn_at": None,
        "withdraw_reason": None,
        "previous_annotations": [],
        "new_annotations": [],
        "previous_snapshot": {},
        "diff": {},
        "affected": {},
        "batch_name": "Batch5258",
    }


class AllFinalCorrectionsMedian5258Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.sara, _ = self.store.add_labeler("Sara5258")
        self.omar, _ = self.store.add_labeler("Omar5258")

    def tearDown(self) -> None:
        self.day.close()

    def _batch(self, name: str) -> int:
        result = parse_csv("id,text\nt-1,one\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        return batch_id

    def _corrections(self, name: str, actors: list[str]) -> None:
        """Deliver one final, then record one correction per actor."""
        batch_id = self._batch(name)
        self.store.assign_batch(batch_id, [self.sara["id"], self.omar["id"]], 1)
        for labeler in (self.sara, self.omar):
            assignment = next(
                row
                for row in self.store.assignments_for_labeler(labeler["id"])
                if row["batch_id"] == batch_id
            )
            self.store.submit(assignment["id"], ann("positive"))
        exporters.make_delivery(self.store, batch_id, "csv", created_by="Lead5258")
        item_id = self.store.list_items(batch_id)[0]["id"]
        for index, actor in enumerate(actors):
            label = "negative" if index % 2 == 0 else "positive"
            exporters.correct_final(
                self.store,
                item_id,
                ann(label),
                f"New fact {index + 1} for {name}.",
                "The delivered final no longer matches the fact.",
                actor,
            )

    def _csv_rows(self) -> list[list[str]]:
        status, raw, _ = self.day.request("GET", "/final-corrections.csv")
        self.assertEqual(status, 200)
        return list(csv.reader(io.StringIO(raw.decode())))

    def test_unit_median_hand_calc(self) -> None:
        rows = (
            [_row("Alpha5258")] * 3
            + [_row("Beta5258")]
            + [_row("Gamma5258")] * 2
            + [_row(""), _row("   ")]
        )
        self.assertEqual(median_all_final_corrections_per_actor(rows), Fraction(2))
        self.assertEqual(median_all_final_corrections_per_actor_text(rows), "2.00")
        rows += [_row("Delta5258")] * 4
        self.assertEqual(median_all_final_corrections_per_actor(rows), Fraction(5, 2))
        self.assertIsNone(median_all_final_corrections_per_actor([]))
        self.assertIsNone(median_all_final_corrections_per_actor([_row("")]))
        self.assertEqual(median_all_final_corrections_per_actor_text([]), "undefined")

    def test_median_hand_calc(self) -> None:
        status, sheet = self.day.get("/final-corrections/print")
        self.assertEqual(status, 200)
        self.assertIn("Corrections 0", sheet)
        self.assertIn(
            "Median final corrections per actor across batches: undefined",
            sheet,
        )
        rows = self._csv_rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][-2], "median_final_corrections_per_batch")
        self.assertEqual(rows[0][-1], "median_all_final_corrections_per_actor")

        self._corrections("One5258", ["Alpha5258", "Alpha5258", "Gamma5258"])
        self._corrections("Two5258", ["Beta5258", "Gamma5258"])
        self._corrections("Three5258", ["Alpha5258"])

        status, sheet = self.day.get("/final-corrections/print")
        self.assertEqual(status, 200)
        self.assertIn("Corrections 6", sheet)
        self.assertIn("Median final corrections per actor across batches: 2.00", sheet)
        rows = self._csv_rows()
        self.assertEqual(len(rows), 7)
        self.assertEqual(rows[0][-1], "median_all_final_corrections_per_actor")
        for row in rows[1:]:
            self.assertEqual(row[-1], "2.00")

        self._corrections("Four5258", ["Delta5258"] * 4)

        status, sheet = self.day.get("/final-corrections/print")
        self.assertEqual(status, 200)
        self.assertIn("Corrections 10", sheet)
        self.assertIn("Median final corrections per actor across batches: 2.50", sheet)
        rows = self._csv_rows()
        self.assertEqual(len(rows), 11)
        for row in rows[1:]:
            self.assertEqual(row[-1], "2.50")


if __name__ == "__main__":
    unittest.main()
