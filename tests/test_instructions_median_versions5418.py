"""Median versions per instruction set beside the instructions.

Hand-calculated first: Alpha5418 carries 3 versions, Beta5418 1
and Gamma5418 2, counts sorted 1/2/3, so the median is 2.00
beside Instruction sets 3 and Versions 6 on the screen, the
printable sheet and every CSV row. Adding Delta5418 with 4
versions makes counts 1/2/3/4 and the even median (2+3)/2 =
2.50 beside Instruction sets 4 and Versions 10. With no
instruction set the median is undefined, never 0, and the CSV
is header only. A set with no version row is not in the
register and is not invented as a zero, and no typical version
count is invented.
"""

import csv
import io
import unittest
from fractions import Fraction
from typing import cast

from labelward.pages.guide_instructions import (
    median_versions_per_instruction_set,
)
from labelward.store_instructions_types import InstructionSetRow
from tests.http_helper import HttpDay


def _set(versions: int) -> InstructionSetRow:
    return cast(InstructionSetRow, {"versions": [{}] * versions})


class InstructionsMedianVersionsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def test_median_hand_values(self) -> None:
        self.assertIsNone(median_versions_per_instruction_set([]))
        self.assertEqual(
            median_versions_per_instruction_set([_set(7), _set(1), _set(7), _set(12)]),
            Fraction(7),
        )
        self.assertEqual(
            median_versions_per_instruction_set([_set(2), _set(9), _set(4)]),
            Fraction(4),
        )
        self.assertEqual(
            median_versions_per_instruction_set([_set(3), _set(4)]),
            Fraction(7, 2),
        )
        self.assertEqual(median_versions_per_instruction_set([_set(5)]), Fraction(5))

    def _add_set(self, name: str, versions: int) -> None:
        created = self.store.create_instruction_set(
            name, ["positive", "negative"], f"{name} version 1.", "Lead5418"
        )
        for number in range(2, versions + 1):
            self.store.add_instruction_version(
                created["id"],
                f"{name} version {number}.",
                f"reason {number}",
                "Lead5418",
            )

    def _rows(self) -> list[list[str]]:
        status, raw = self.day.get("/instructions.csv")
        self.assertEqual(status, 200)
        return list(csv.reader(io.StringIO(raw)))

    def test_median_screen_print_and_csv(self) -> None:
        self._add_set("Alpha5418", 3)
        self._add_set("Beta5418", 1)
        self._add_set("Gamma5418", 2)
        for path in ("/instructions", "/instructions/print"):
            status, page = self.day.get(path)
            self.assertEqual(status, 200)
            self.assertIn("Median versions per instruction set: 2.00", page)
        status, sheet = self.day.get("/instructions/print")
        self.assertEqual(status, 200)
        self.assertIn("Instruction sets 3", sheet)
        self.assertIn("Versions 6", sheet)
        rows = self._rows()
        self.assertEqual(
            rows[0],
            [
                "set",
                "labels",
                "version",
                "status",
                "text",
                "reason",
                "written_by",
                "detail",
                "median_versions_per_instruction_set",
            ],
        )
        self.assertEqual(len(rows), 7)
        self.assertEqual([row[-1] for row in rows[1:]], ["2.00"] * 6)

        self._add_set("Delta5418", 4)
        for path in ("/instructions", "/instructions/print"):
            status, page = self.day.get(path)
            self.assertEqual(status, 200)
            self.assertIn("Median versions per instruction set: 2.50", page)
        status, sheet = self.day.get("/instructions/print")
        self.assertEqual(status, 200)
        self.assertIn("Instruction sets 4", sheet)
        self.assertIn("Versions 10", sheet)
        rows = self._rows()
        self.assertEqual(len(rows), 11)
        self.assertEqual([row[-1] for row in rows[1:]], ["2.50"] * 10)

    def test_empty_median_undefined(self) -> None:
        for path in ("/instructions", "/instructions/print"):
            status, page = self.day.get(path)
            self.assertEqual(status, 200)
            self.assertIn("Median versions per instruction set: undefined", page)
        rows = self._rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][-1], "median_versions_per_instruction_set")
        self.assertEqual(len(rows[0]), 9)


if __name__ == "__main__":
    unittest.main()
