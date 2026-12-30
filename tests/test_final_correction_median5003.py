"""Median final corrections per batch beside the register.

Hand-calculated first: Alpha5003 records 3 final corrections,
Beta5003 1, Gamma5003 2, and a quiet batch none. Counts sorted
1/2/3, so the median is 2.00 beside Corrections 6 on the printable
register and every CSV row. Adding Delta5003 with 4 corrections
gives counts 1/2/3/4 and median (2+3)/2 = 2.50. An empty register
is undefined, never 0, and its CSV is header only.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward import exporters
from labelward.import_csv import parse_csv
from labelward.pages.all_final_corrections_print import (
    median_final_corrections_per_batch,
    median_final_corrections_per_batch_text,
)
from labelward.store_admin_types import AllFinalCorrectionRow
from tests.http_helper import HttpDay
from tests.test_final_correction import ann

LABELS = ["positive", "negative"]


def _row(batch_name: str) -> AllFinalCorrectionRow:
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
        "corrected_by": "Lead5003",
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
        "batch_name": batch_name,
    }


class FinalCorrectionMedian5003Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.sara, _ = self.store.add_labeler("Sara5003")
        self.omar, _ = self.store.add_labeler("Omar5003")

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

    def _corrections(self, name: str, count: int) -> None:
        """Deliver one final, then record exactly ``count`` corrections."""
        batch_id = self._batch(name)
        self.store.assign_batch(batch_id, [self.sara["id"], self.omar["id"]], 1)
        for labeler in (self.sara, self.omar):
            assignment = next(
                row
                for row in self.store.assignments_for_labeler(labeler["id"])
                if row["batch_id"] == batch_id
            )
            self.store.submit(assignment["id"], ann("positive"))
        exporters.make_delivery(self.store, batch_id, "csv", created_by="Lead5003")
        item_id = self.store.list_items(batch_id)[0]["id"]
        for index in range(count):
            label = "negative" if index % 2 == 0 else "positive"
            exporters.correct_final(
                self.store,
                item_id,
                ann(label),
                f"New fact {index + 1} for {name}.",
                "The delivered final no longer matches the fact.",
                "Lead5003",
            )

    def _csv_rows(self) -> list[list[str]]:
        status, raw, _ = self.day.request("GET", "/final-corrections.csv")
        self.assertEqual(status, 200)
        return list(csv.reader(io.StringIO(raw.decode())))

    def test_median_hand_calc(self) -> None:
        status, sheet = self.day.get("/final-corrections/print")
        self.assertEqual(status, 200)
        self.assertIn("Corrections 0", sheet)
        self.assertIn("Median final corrections per batch: undefined", sheet)
        rows = self._csv_rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][-2], "median_final_corrections_per_batch")
        self.assertEqual(rows[0][-1], "median_all_final_corrections_per_actor")

        self._corrections("Alpha5003", 3)
        self._corrections("Beta5003", 1)
        self._corrections("Gamma5003", 2)
        self._batch("Quiet5003")

        status, sheet = self.day.get("/final-corrections/print")
        self.assertEqual(status, 200)
        self.assertIn("Corrections 6", sheet)
        self.assertIn("Median final corrections per batch: 2.00", sheet)
        rows = self._csv_rows()
        self.assertEqual(len(rows), 7)
        self.assertEqual(rows[0][-2], "median_final_corrections_per_batch")
        self.assertEqual(rows[0][-1], "median_all_final_corrections_per_actor")
        self.assertEqual([row[-2] for row in rows[1:]], ["2.00"] * 6)
        self.assertEqual([row[-1] for row in rows[1:]], ["6.00"] * 6)

        self._corrections("Delta5003", 4)
        status, sheet = self.day.get("/final-corrections/print")
        self.assertEqual(status, 200)
        self.assertIn("Corrections 10", sheet)
        self.assertIn("Median final corrections per batch: 2.50", sheet)
        rows = self._csv_rows()
        self.assertEqual(len(rows), 11)
        self.assertEqual([row[-2] for row in rows[1:]], ["2.50"] * 10)
        self.assertEqual([row[-1] for row in rows[1:]], ["10.00"] * 10)

    def test_median_unit_edges(self) -> None:
        self.assertIsNone(median_final_corrections_per_batch([]))
        self.assertEqual(median_final_corrections_per_batch_text([]), "undefined")
        entries = [
            _row(name)
            for name, count in (("a", 7), ("b", 1), ("c", 7), ("d", 12))
            for _ in range(count)
        ]
        self.assertEqual(median_final_corrections_per_batch(entries), Fraction(7))


if __name__ == "__main__":
    unittest.main()
