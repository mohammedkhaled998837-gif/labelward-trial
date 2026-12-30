"""Blank GET query values are read as typed, not dropped.

Worked example: fiscal start April (4). One batch of 3 tasks
recorded 2027-04-15, so month 2027-04 imports 3. A blank ``level=``
in the address is a typed empty choice: it must be refused naming
the level, never silently replaced by the month default. A named
level shows the month figures; an absent level opens the form as
before; a blank month start stays "not chosen".
"""

import unittest

from labelward.importers import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class BlankQueryTypedTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.addCleanup(self.day.close)
        result = parse_csv("id,text\n1,أ\n2,ب\n3,ج\n", LABELS)
        assert not result["errors"], result["errors"]
        self.day.store.create_batch_from_import(
            "April batch",
            "classification",
            LABELS,
            "csv",
            result,
            recorded_date="2027-04-15",
        )
        self.day.store.set_fiscal_start_month(4, "Lead")

    def test_blank_level_refused_by_name_no_figures(self) -> None:
        status, page = self.day.get("/periods?level=&period=2027-04")
        self.assertEqual(status, 200)
        self.assertIn("unknown period level", page)
        self.assertNotIn("month 2027-04 (2027-04-01", page)

    def test_blank_or_unknown_level_alone_refused_by_name(self) -> None:
        for address in ("/periods?level=", "/periods?level=banana"):
            status, page = self.day.get(address)
            self.assertEqual(status, 200)
            self.assertIn("unknown period level", page)
            self.assertNotIn("imported 3", page)

    def test_named_level_shows_month_figures(self) -> None:
        status, page = self.day.get("/periods?level=month&period=2027-04")
        self.assertEqual(status, 200)
        self.assertIn("month 2027-04 (2027-04-01", page)
        self.assertIn("imported 3", page)

    def test_absent_level_and_blank_start_unchanged(self) -> None:
        status, page = self.day.get("/periods")
        self.assertEqual(status, 200)
        self.assertIn("Show period", page)
        self.assertNotIn("unknown period level", page)
        status, page = self.day.get("/month?start=&end=2027-04-30")
        self.assertEqual(status, 200)
        self.assertNotIn("to 2027-04-30</h2>", page)


if __name__ == "__main__":
    unittest.main()
