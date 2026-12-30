"""Entered joined date is what screen, print, and CSV show as joined.

Hand first: POST Sara joined_date=2026-12-01. The roster screen,
printable roster, roster CSV, and labeler report must all read
"joined 2026-12-01" (CSV cell 2026-12-01), never the record-creation
timestamp. Omar with blank joined_date shows a plain YYYY-MM-DD date
(blank = today), not a timestamp.
"""

import csv
import io
import re
import unittest

from tests.http_helper import HttpDay


class JoinedDateShownTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()

    def tearDown(self) -> None:
        self.day.close()

    def test_entered_joined_date_shown_everywhere(self) -> None:
        day = self.day
        status, _, _ = day.post_form(
            "/labelers", {"name": "Sara5680", "joined_date": "2026-12-01"}
        )
        self.assertIn(status, (200, 303))
        status, _, _ = day.post_form(
            "/labelers", {"name": "Omar5680", "joined_date": ""}
        )
        self.assertIn(status, (200, 303))

        status, page = day.get("/labelers")
        self.assertEqual(status, 200)
        self.assertIn("joined 2026-12-01", page)
        self.assertNotRegex(page, r"joined \d{4}-\d{2}-\d{2}T")

        status, sheet = day.get("/labelers/print")
        self.assertEqual(status, 200)
        self.assertIn("joined 2026-12-01", sheet)

        status, text = day.get("/labelers.csv")
        self.assertEqual(status, 200)
        rows = {r["labeler"]: r for r in csv.DictReader(io.StringIO(text))}
        self.assertEqual(rows["Sara5680"]["joined"], "2026-12-01")
        self.assertRegex(rows["Omar5680"]["joined"], r"^\d{4}-\d{2}-\d{2}$")

        sara = next(r for r in day.store.list_labelers() if r["name"] == "Sara5680")
        status, report = day.get(f"/labeler/{sara['id']}/print")
        self.assertEqual(status, 200)
        self.assertIn("joined 2026-12-01", report)
        self.assertNotRegex(report, r"joined \d{4}-\d{2}-\d{2}T")
        self.assertIsNone(re.search(r"joined \d{4}-\d{2}-\d{2}T", page))


if __name__ == "__main__":
    unittest.main()
