"""Unknown GET query parameter names are read as typed, not ignored.

Worked example: fiscal start April (4). One batch of 3 tasks
recorded 2027-04-15, so month 2027-04 imports 3. A parameter name
the page does not read (``levl=month`` on /periods, ``strat=`` on
/month) is a typo nobody chose: it must be refused naming the
parameter, never silently dropped so the default month or an
unchosen period is shown as if asked. The parameters each page
reads, and an absent query, behave as before.
"""

import unittest

from labelward.importers import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class UnknownQueryParamTypedTest(unittest.TestCase):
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

    def test_unknown_parameter_refused_by_name_no_figures(self) -> None:
        cases = (
            ("/periods?levl=month&period=2027-04", "levl"),
            ("/month?strat=2027-04-01&end=2027-04-30", "strat"),
            ("/month/report.md?start=2027-04-01&end=2027-04-30&x=1", "x"),
            ("/backup?foldr=somewhere", "foldr"),
            ("/?dashbord=1", "dashbord"),
        )
        for address, name in cases:
            status, page = self.day.get(address)
            self.assertEqual(status, 400, address)
            self.assertIn(name, page)
            self.assertNotIn("imported 3", page)

    def test_blank_and_control_parameter_names_refused_named(self) -> None:
        status, page = self.day.get("/periods?=month&period=2027-04")
        self.assertEqual(status, 400)
        self.assertIn("blank", page)
        self.assertNotIn("imported 3", page)
        status, page = self.day.get("/periods?lev%0Bl=month&period=2027-04")
        self.assertEqual(status, 400)
        self.assertIn("U+000B", page)
        self.assertNotIn("imported 3", page)

    def test_read_parameters_and_absent_query_unchanged(self) -> None:
        status, page = self.day.get("/periods?level=month&period=2027-04")
        self.assertEqual(status, 200)
        self.assertIn("month 2027-04 (2027-04-01", page)
        self.assertIn("imported 3", page)
        status, page = self.day.get("/month?start=2027-04-01&end=2027-04-30")
        self.assertEqual(status, 200)
        self.assertIn("2027-04-30", page)
        status, page = self.day.get("/periods")
        self.assertEqual(status, 200)
        self.assertIn("Show period", page)
        status, page = self.day.get("/backup?folder=")
        self.assertEqual(status, 200)
        status, page = self.day.get("/?msg=hello2782")
        self.assertEqual(status, 200)
        self.assertIn("hello2782", page)


if __name__ == "__main__":
    unittest.main()
