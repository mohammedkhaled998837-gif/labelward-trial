"""Median done percent across standing shift handovers.

Hand-calculated first: standing handovers done shares are
A 1 of 2 = 50.00, B 3 of 4 = 75.00, C 0 of 1 = 0.00, so the
median (middle value, NIST/SEMATECH e-Handbook 1.3.5.1) is
50.00, while the pooled share would be 4 of 7 = 57.14 — each
handover weighs equally. A standing handover with no items
(percent undefined) and a withdrawn handover at 1 of 1 = 100.00
stay outside the median. Adding standing D at 1 of 4 = 25.00
gives shares 0, 25, 50, 75, whose median is the mean of the two
middle values, (25 + 50) / 2 = 37.50. No standing handover with
standing items means the median is undefined, never 0.
"""

import csv
import io
import unittest

from tests.http_helper import HttpDay


def _handover(day: HttpDay, shift: str, done: int, total: int) -> int:
    store = day.store
    handover_id = store.create_handover(
        shift,
        from_name="Sara",
        to_name="Omar",
        note=f"{shift} note",
        created_by="QA lead",
    )
    for index in range(total):
        item = store.add_handover_item(
            handover_id, f"{shift} item {index}", owner="Omar", created_by="Sara"
        )
        if index < done:
            store.close_handover_item(handover_id, item, actor="Omar")
    return int(handover_id)


class HandoverMedianDoneTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()

    def tearDown(self) -> None:
        self.day.close()

    def test_median_done_percent_screen_print_csv(self) -> None:
        day = self.day
        _handover(day, "A4747", done=1, total=2)
        _handover(day, "B4747", done=3, total=4)
        _handover(day, "C4747", done=0, total=1)
        _handover(day, "Empty4747", done=0, total=0)
        withdrawn = _handover(day, "Gone4747", done=1, total=1)
        day.store.withdraw_handover(withdrawn, "written twice", "QA lead")

        status, page = day.get("/handover")
        self.assertEqual(status, 200)
        self.assertIn("Median done percent 50.00%", page)
        status, sheet = day.get("/handover/print")
        self.assertEqual(status, 200)
        self.assertIn("Median done percent", sheet)
        self.assertIn("50.00%", sheet)
        status, raw = day.get("/handover.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0][-2:], ["median_done_percent", "median_handovers_per_creator"]
        )
        self.assertEqual(len(rows), 6)
        self.assertTrue(all(row[-2:] == ["50.00", "4.00"] for row in rows[1:]))

        _handover(day, "D4747", done=1, total=4)
        status, page = day.get("/handover")
        self.assertEqual(status, 200)
        self.assertIn("Median done percent 37.50%", page)
        status, raw = day.get("/handover.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertTrue(all(row[-2:] == ["37.50", "5.00"] for row in rows[1:]))

    def test_median_undefined_without_standing_items(self) -> None:
        day = self.day
        _handover(day, "Empty4747", done=0, total=0)
        status, page = day.get("/handover")
        self.assertEqual(status, 200)
        self.assertIn("Median done percent undefined", page)
        status, raw = day.get("/handover.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(rows[1][-2:], ["undefined", "1.00"])


if __name__ == "__main__":
    unittest.main()
