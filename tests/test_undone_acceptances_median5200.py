"""Median undone acceptances per actor beside the batch register.

Hand-calculated first: Alpha5200 undoes 3 acceptances,
Beta5200 once and Gamma5200 twice in the same batch, and one
undo has no recorded actor and stays outside the median.
Counts sorted 1/2/3, so the median is 2.00 beside Undone
acceptances 7, on the printed register and every CSV row.
Adding Delta5200 with 4 undos makes counts 1/2/3/4 and the
even median (2+3)/2 = 2.50 beside Undone acceptances 11.
A batch with no undone acceptance is undefined, never 0,
CSV header only with the median column last.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.importers import parse_csv
from labelward.pages.undone_acceptances_print import (
    median_undone_acceptances_per_actor,
)
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def make_batch(day: HttpDay, name: str, tasks: int) -> int:
    rows = "".join(f"t-{number},task {number}\n" for number in range(1, tasks + 1))
    result = parse_csv(f"id,text\n{rows}", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = day.store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    return int(batch_id)


class UndoneAcceptancesMedianTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.main = make_batch(self.day, "Undone median main", 11)
        self.empty = make_batch(self.day, "Undone median empty", 1)
        sara, _ = self.store.add_labeler("Sara")
        self.store.assign_batch(self.main, [sara["id"]], 0)
        for assignment in self.store.assignments_for_labeler(sara["id"]):
            self.store.submit(assignment["id"], [{"label": "positive"}])
        accepted = self.store.accept_all_singles(self.main, "Lead", "All clear.")
        self.assertEqual(len(accepted), 11)
        self.items = [item["id"] for item in self.store.list_items(self.main)]
        self.next_item = 0

    def tearDown(self) -> None:
        self.day.close()

    def _undo(self, actor: str | None, count: int) -> None:
        for _ in range(count):
            item_id = self.items[self.next_item]
            self.next_item += 1
            self.assertTrue(self.store.undo_accept_single(item_id, actor))

    def _csv_rows(self, batch_id: int) -> list[list[str]]:
        status, raw = self.day.get(f"/batch/{batch_id}/undone-acceptances.csv")
        self.assertEqual(status, 200)
        return list(csv.reader(io.StringIO(raw)))

    def test_empty_undefined(self) -> None:
        status, sheet = self.day.get(f"/batch/{self.empty}/undone-acceptances/print")
        self.assertEqual(status, 200)
        self.assertIn("Median undone acceptances per actor: undefined", sheet)
        rows = self._csv_rows(self.empty)
        self.assertEqual(
            rows,
            [["detail", "undone_by", "when", "median_undone_acceptances_per_actor"]],
        )
        self.assertIsNone(median_undone_acceptances_per_actor([]))

    def test_median_beside_register(self) -> None:
        self._undo("Alpha5200", 3)
        self._undo("Beta5200", 1)
        self._undo("Gamma5200", 2)
        self._undo(None, 1)

        status, sheet = self.day.get(f"/batch/{self.main}/undone-acceptances/print")
        self.assertEqual(status, 200)
        self.assertIn("Undone acceptances 7", sheet)
        self.assertIn("Median undone acceptances per actor: 2.00", sheet)
        rows = self._csv_rows(self.main)
        self.assertEqual(
            rows[0],
            ["detail", "undone_by", "when", "median_undone_acceptances_per_actor"],
        )
        self.assertEqual(len(rows), 1 + 7)
        self.assertEqual([row[3] for row in rows[1:]], ["2.00"] * 7)

        self._undo("Delta5200", 4)
        status, sheet = self.day.get(f"/batch/{self.main}/undone-acceptances/print")
        self.assertEqual(status, 200)
        self.assertIn("Undone acceptances 11", sheet)
        self.assertIn("Median undone acceptances per actor: 2.50", sheet)
        rows = self._csv_rows(self.main)
        self.assertEqual(len(rows), 1 + 11)
        self.assertEqual([row[3] for row in rows[1:]], ["2.50"] * 11)

        events = [
            event
            for event in self.store.list_events(
                self.main, self.store.count_events(self.main)
            )
            if event["kind"] == "accept_single_undone"
        ]
        self.assertEqual(median_undone_acceptances_per_actor(events), Fraction(5, 2))


if __name__ == "__main__":
    unittest.main()
