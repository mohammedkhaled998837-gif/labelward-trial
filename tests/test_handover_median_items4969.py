"""Median standing items per standing shift handover.

Hand-calculated first: standing handovers carry A 2 items,
B 4 items, C 1 item and Empty 0 items, sorted 0, 1, 2, 4, so
the median (middle value, mean of the two middle values for an
even count, NIST/SEMATECH e-Handbook 1.3.5.1) is (1 + 2) / 2 =
1.50 beside the median done percent; each standing handover
weighs equally, including the one with no items at a true 0,
while a withdrawn handover with 10 items stays outside. Adding
standing D with 9 items gives counts 0, 1, 2, 4, 9, whose
median is 2.00. With no standing handover the median is
undefined, never 0; a single standing handover with no items
gives a true 0.00. No typical item count is sourced, so none
is applied.
"""

import csv
import io
import unittest

from tests.http_helper import HttpDay


def _handover(day: HttpDay, shift: str, total: int) -> int:
    store = day.store
    handover_id = store.create_handover(
        shift,
        from_name="Sara",
        to_name="Omar",
        note=f"{shift} note",
        created_by="QA lead",
    )
    for index in range(total):
        store.add_handover_item(
            handover_id, f"{shift} item {index}", owner="Omar", created_by="Sara"
        )
    return int(handover_id)


class HandoverMedianItemsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()

    def tearDown(self) -> None:
        self.day.close()

    def test_median_items_screen_print_csv(self) -> None:
        day = self.day
        _handover(day, "A4969", total=2)
        _handover(day, "B4969", total=4)
        _handover(day, "C4969", total=1)
        _handover(day, "Empty4969", total=0)
        withdrawn = _handover(day, "Gone4969", total=10)
        day.store.withdraw_handover(withdrawn, "written twice", "QA lead")

        status, page = day.get("/handover")
        self.assertEqual(status, 200)
        self.assertIn("Median items per standing handover 1.50", page)
        status, sheet = day.get("/handover/print")
        self.assertEqual(status, 200)
        self.assertIn("Median items per standing handover", sheet)
        self.assertIn("1.50", sheet)
        status, raw = day.get("/handover.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertIn("median_items_per_handover", rows[0])
        column = rows[0].index("median_items_per_handover")
        self.assertEqual(len(rows), 6)
        self.assertTrue(all(row[column] == "1.50" for row in rows[1:]))

        _handover(day, "D4969", total=9)
        status, page = day.get("/handover")
        self.assertEqual(status, 200)
        self.assertIn("Median items per standing handover 2.00", page)
        status, raw = day.get("/handover.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        column = rows[0].index("median_items_per_handover")
        self.assertTrue(all(row[column] == "2.00" for row in rows[1:]))

    def test_median_undefined_without_standing_handover(self) -> None:
        day = self.day
        status, page = day.get("/handover")
        self.assertEqual(status, 200)
        self.assertIn("Median items per standing handover undefined", page)
        _handover(day, "Empty4969", total=0)
        status, page = day.get("/handover")
        self.assertEqual(status, 200)
        self.assertIn("Median items per standing handover 0.00", page)
        status, raw = day.get("/handover.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        column = rows[0].index("median_items_per_handover")
        self.assertEqual(rows[1][column], "0.00")


if __name__ == "__main__":
    unittest.main()
