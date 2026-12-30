"""Median wage corrections per corrected entry in one statement.

Hand-calculated first: entries for Alpha5402, Beta5402 and
Gamma5402 are corrected 3, 1 and 2 times (each correction adds
one hour at rate 10, so each moves pay by +10.00), sorted 1/2/3,
so the median corrections per corrected entry is 2.00 beside
Corrections 6, entries corrected 3 and total change +60.00, on
the printed sheet and every CSV row. Correcting Delta5402's
entry 4 times makes the counts 1/2/3/4 and the even median
(2 + 3) / 2 = 2.50 beside Corrections 10 and total change
+100.00. An entry nobody corrected is not invented as a zero;
a statement with no correction at all is undefined, never zero,
and its CSV is the seventeen-column header only.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.pages.wages_statement import (
    median_wage_corrections_per_entry,
)
from tests.http_helper import HttpDay


class WageCorrectionsMedian5402Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        store = self.day.store
        self.labelers = {}
        for name in ("Alpha5402", "Beta5402", "Gamma5402", "Delta5402"):
            entry, _ = store.add_labeler(name)
            self.labelers[name] = entry["id"]
        self.statement = store.create_wage_statement(
            "2027-04-01", "2027-04-30", "EGP", "2", created_by="QA lead"
        )
        for name in self.labelers:
            store.add_wage_entry(
                self.statement,
                self.labelers[name],
                "10",
                "10",
                recorded_by="QA lead",
            )
        statement = store.get_wage_statement(self.statement)
        assert statement is not None
        self.entries = {e["labeler_name"]: e["id"] for e in statement["entries"]}
        for name, times in (
            ("Alpha5402", 3),
            ("Beta5402", 1),
            ("Gamma5402", 2),
        ):
            self._correct(name, times)
        self.empty = store.create_wage_statement(
            "2027-05-01", "2027-05-31", "EGP", "2", created_by="QA lead"
        )
        store.add_wage_entry(
            self.empty,
            self.labelers["Alpha5402"],
            "5",
            "10",
            recorded_by="QA lead",
        )

    def _correct(self, name: str, times: int) -> None:
        store = self.day.store
        statement = store.get_wage_statement(self.statement)
        assert statement is not None
        hours = int(
            next(e["hours"] for e in statement["entries"] if e["labeler_name"] == name)
        )
        for step in range(1, times + 1):
            store.correct_wage_entry(
                self.statement,
                self.entries[name],
                str(hours + step),
                "10",
                reason=f"Shift {step} found.",
                actor="QA lead",
            )

    def tearDown(self) -> None:
        self.day.close()

    def test_median_corrections_per_corrected_entry(self) -> None:
        self.assertEqual(median_wage_corrections_per_entry([7, 1, 7, 12]), Fraction(7))
        self.assertEqual(median_wage_corrections_per_entry([2, 9, 4]), Fraction(4))
        self.assertEqual(median_wage_corrections_per_entry([3, 4]), Fraction(7, 2))
        self.assertEqual(median_wage_corrections_per_entry([5]), Fraction(5))
        self.assertIsNone(median_wage_corrections_per_entry([]))

        status, sheet = self.day.get(f"/wages/{self.statement}/corrections/print")
        self.assertEqual(status, 200)
        self.assertIn("Corrections 6", sheet)
        self.assertIn("entries corrected 3", sheet)
        self.assertIn("total change +60.00", sheet)
        self.assertIn("Median corrections per corrected entry: 2.00", sheet)
        status, raw, _ = self.day.request(
            "GET", f"/wages/{self.statement}/corrections.csv"
        )
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
        self.assertEqual(rows[0][-1], "median_wage_corrections_per_entry")
        self.assertEqual(len(rows), 1 + 6)
        self.assertEqual({row[-1] for row in rows[1:]}, {"2.00"})

        self._correct("Delta5402", 4)
        status, sheet = self.day.get(f"/wages/{self.statement}/corrections/print")
        self.assertEqual(status, 200)
        self.assertIn("Corrections 10", sheet)
        self.assertIn("entries corrected 4", sheet)
        self.assertIn("total change +100.00", sheet)
        self.assertIn("Median corrections per corrected entry: 2.50", sheet)
        status, raw, _ = self.day.request(
            "GET", f"/wages/{self.statement}/corrections.csv"
        )
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
        self.assertEqual(len(rows), 1 + 10)
        self.assertEqual({row[-1] for row in rows[1:]}, {"2.50"})

        status, sheet = self.day.get(f"/wages/{self.empty}/corrections/print")
        self.assertEqual(status, 200)
        self.assertIn("Corrections 0", sheet)
        self.assertIn("Median corrections per corrected entry: undefined", sheet)
        status, raw, _ = self.day.request("GET", f"/wages/{self.empty}/corrections.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
        self.assertEqual(len(rows), 1)
        self.assertEqual(len(rows[0]), 17)
        self.assertEqual(rows[0][-1], "median_wage_corrections_per_entry")


if __name__ == "__main__":
    unittest.main()
