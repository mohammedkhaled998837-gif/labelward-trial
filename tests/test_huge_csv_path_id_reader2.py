"""A huge id in a .csv address is a named 404, not a 500.

By hand: an id of 5000 nines cannot exist (ids are whole numbers
the program wrote, at most 19 digits), so every address carrying
it answers the same named 404 the plain address already gives,
whether or not a .csv suffix follows the id. Before the fix the
.csv form reached int() past Python's digit limit and answered
500.
"""

import unittest

from tests.http_helper import HttpDay


class HugeCsvPathIdTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()

    def tearDown(self) -> None:
        self.day.close()

    def test_huge_id_csv_is_named_404_like_plain(self) -> None:
        huge = "9" * 5000
        status, page = self.day.get(f"/import-report/{huge}")
        self.assertEqual(status, 404)
        self.assertIn("not a plain", page)
        status, page = self.day.get(f"/import-report/{huge}.csv")
        self.assertEqual(status, 404)
        self.assertIn("not a plain", page)
        # A plain missing id still answers its ordinary 404.
        status, _ = self.day.get("/import-report/999999.csv")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
