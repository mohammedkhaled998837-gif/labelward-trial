"""Median standing shift handovers per named creator.

Hand-calculated first: Alpha5414 writes 3 standing handovers,
Beta5414 1 and Gamma5414 2, and one more Alpha5414 handover is
withdrawn and stays outside. Counts sorted 1/2/3, so the median
(middle value, mean of the two middle values for an even count,
NIST/SEMATECH e-Handbook 1.3.5.1) is 2.00 beside Handovers 7 and
Standing 6, on the screen, the printed sheet and every CSV row.
Delta5414 then writes 4 standing handovers: counts 1/2/3/4,
median (2+3)/2 = 2.50 beside Handovers 11 and Standing 10. With
no standing handover the median is undefined, never 0, and the
CSV is the header only with the new column last. No typical
handover count per creator is sourced, so none is applied.
"""

import csv
import io
import unittest
from typing import cast

from labelward.pages.handover import median_handovers_per_creator
from labelward.store_handover import HandoverRow
from tests.http_helper import HttpDay

HEADER = [
    "shift",
    "from",
    "to",
    "state",
    "acknowledged_by",
    "open_items",
    "done_items",
    "done_percent",
    "detail",
    "median_items_per_handover",
    "median_done_percent",
    "median_handovers_per_creator",
]


def _row(creator: str, withdrawn: bool = False) -> HandoverRow:
    return cast(
        HandoverRow,
        {
            "created_by": creator,
            "withdrawn_at": "2026-12-30T00:00:00+00:00" if withdrawn else None,
        },
    )


def _write(day: HttpDay, shift: str, creator: str) -> int:
    return int(
        day.store.create_handover(
            shift,
            from_name="Sara5414",
            to_name="Omar5414",
            note=f"{shift} note",
            created_by=creator,
        )
    )


class HandoverMedianCreator5414Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()

    def tearDown(self) -> None:
        self.day.close()

    def test_unit_counts(self) -> None:
        self.assertIsNone(median_handovers_per_creator([]))
        self.assertIsNone(median_handovers_per_creator([_row("Alpha5414", True)]))
        self.assertIsNone(median_handovers_per_creator([_row("  ")]))
        rows = (
            [_row("Alpha5414")] * 3
            + [_row("Beta5414")]
            + [_row("Gamma5414")] * 2
            + [_row("Alpha5414", True), _row("")]
        )
        self.assertEqual(median_handovers_per_creator(rows), "2.00")
        self.assertEqual(
            median_handovers_per_creator(rows + [_row("Delta5414")] * 4),
            "2.50",
        )
        # The same creator with spaces around the name is one creator:
        # " A5414 " twice plus "A5414" once is 3 against B5414's 1,
        # so the even median is (1+3)/2 = 2.00.
        spaced = [_row(" A5414 "), _row(" A5414 "), _row("A5414"), _row("B5414")]
        self.assertEqual(median_handovers_per_creator(spaced), "2.00")

    def test_median_screen_print_csv(self) -> None:
        day = self.day
        for index in range(3):
            _write(day, f"Alpha5414-{index}", "Alpha5414")
        _write(day, "Beta5414-0", "Beta5414")
        for index in range(2):
            _write(day, f"Gamma5414-{index}", "Gamma5414")
        withdrawn = _write(day, "Gone5414", "Alpha5414")
        day.store.withdraw_handover(withdrawn, "written twice", "Alpha5414")

        status, page = day.get("/handover")
        self.assertEqual(status, 200)
        self.assertIn("Median handovers per creator 2.00", page)
        status, sheet = day.get("/handover/print")
        self.assertEqual(status, 200)
        self.assertIn("Handovers 7", sheet)
        self.assertIn("Standing 6", sheet)
        self.assertIn("Median handovers per creator", sheet)
        self.assertIn("2.00", sheet)
        status, raw = day.get("/handover.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(rows[0], HEADER)
        self.assertEqual(len(rows), 8)
        self.assertTrue(all(row[-1] == "2.00" for row in rows[1:]))

        for index in range(4):
            _write(day, f"Delta5414-{index}", "Delta5414")
        status, page = day.get("/handover")
        self.assertEqual(status, 200)
        self.assertIn("Median handovers per creator 2.50", page)
        status, sheet = day.get("/handover/print")
        self.assertEqual(status, 200)
        self.assertIn("Handovers 11", sheet)
        self.assertIn("Standing 10", sheet)
        self.assertIn("2.50", sheet)
        status, raw = day.get("/handover.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(rows[0], HEADER)
        self.assertEqual(len(rows), 12)
        self.assertTrue(all(row[-1] == "2.50" for row in rows[1:]))

    def test_median_undefined_without_standing_handover(self) -> None:
        day = self.day
        status, page = day.get("/handover")
        self.assertEqual(status, 200)
        self.assertIn("Median handovers per creator undefined", page)
        status, sheet = day.get("/handover/print")
        self.assertEqual(status, 200)
        self.assertIn("Median handovers per creator", sheet)
        self.assertIn("undefined", sheet)
        status, raw = day.get("/handover.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(rows, [HEADER])


if __name__ == "__main__":
    unittest.main()
