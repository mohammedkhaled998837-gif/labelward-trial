"""Median undone adjudications per actor beside the register.

Hand first: Alpha5186 undoes an adjudication 3 times, Beta5186
once, Gamma5186 twice, and one undo has no recorded actor and
stays outside; sorted 1/2/3 median 2.00 beside Undone
adjudications 7. Delta5186 then undoes 4 times: sorted 1/2/3/4
median (2+3)/2 = 2.50 beside Undone adjudications 11. A batch
with no undo is undefined, its CSV header only with the new
column last.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from labelward.pages.undone_adjudications_print import (
    median_undone_adjudications_per_actor,
)
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class UndoneAdjudicationsMedian5186Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv(
            "id,text\nt-0,one\nt-1,two\nt-2,three\nt-3,four\nt-4,five\n",
            LABELS,
        )
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "Undone median5186", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        self.items = {
            item["external_id"]: item["id"]
            for item in self.store.list_items(self.batch_id)
        }

    def tearDown(self) -> None:
        self.day.close()

    def undo(self, task: str, actor: str | None, count: int) -> None:
        for _ in range(count):
            self.store.adjudicate(
                self.items[task],
                [{"label": "positive", "bbox": None, "coord": None}],
                "clear",
                "Lead5186",
            )
            self.assertTrue(self.store.undo_adjudication(self.items[task], actor))

    def test_median_beside_counts_and_csv(self) -> None:
        self.assertIsNone(median_undone_adjudications_per_actor([]))
        self.assertIsNone(
            median_undone_adjudications_per_actor(
                [{"actor": None}, {"actor": ""}, {"actor": "  "}]
            )
        )
        status, sheet = self.day.get(
            f"/batch/{self.batch_id}/undone-adjudications/print"
        )
        self.assertEqual(status, 200)
        self.assertIn("Undone adjudications 0", sheet)
        self.assertIn("Median undone adjudications per actor: undefined", sheet)
        status, raw = self.day.get(f"/batch/{self.batch_id}/undone-adjudications.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows,
            [["detail", "undone_by", "when", "median_undone_adjudications_per_actor"]],
        )

        self.undo("t-0", "Alpha5186", 3)
        self.undo("t-1", "Beta5186", 1)
        self.undo("t-2", "Gamma5186", 2)
        self.undo("t-3", None, 1)
        status, sheet = self.day.get(
            f"/batch/{self.batch_id}/undone-adjudications/print"
        )
        self.assertIn("Undone adjudications 7", sheet)
        self.assertIn("Median undone adjudications per actor: 2.00", sheet)
        status, raw = self.day.get(f"/batch/{self.batch_id}/undone-adjudications.csv")
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1 + 7)
        self.assertEqual([row[3] for row in rows[1:]], ["2.00"] * 7)

        self.undo("t-4", "Delta5186", 4)
        status, sheet = self.day.get(
            f"/batch/{self.batch_id}/undone-adjudications/print"
        )
        self.assertIn("Undone adjudications 11", sheet)
        self.assertIn("Median undone adjudications per actor: 2.50", sheet)
        status, raw = self.day.get(f"/batch/{self.batch_id}/undone-adjudications.csv")
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1 + 11)
        self.assertEqual([row[3] for row in rows[1:]], ["2.50"] * 11)


if __name__ == "__main__":
    unittest.main()
