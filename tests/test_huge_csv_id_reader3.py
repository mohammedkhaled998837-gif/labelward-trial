"""A huge id before .csv is a named 404, not a 500.

Hand expectation: the address-id guard already answers a plain
huge id (thousands of digits, past int()'s conversion limit and
past sqlite's int64) with a named 404. The same id written before
.csv -- /period-report/<id>.csv, /item/<id>.csv,
/batch/1/review-sample/<id>.csv -- is the same nonexistent record,
so it gets the same 404, never a 500 page. An ordinary unknown id
999999.csv stays 404 as before.
"""

import unittest

from tests.http_helper import HttpDay


class HugeCsvIdTest(unittest.TestCase):
    def test_huge_id_before_csv_is_404_not_500(self) -> None:
        day = HttpDay()
        huge = "9" * 5000
        for path in (
            f"/period-report/{huge}.csv",
            f"/item/{huge}.csv",
            f"/batch/1/review-sample/{huge}.csv",
            "/period-report/999999.csv",
        ):
            status, _raw = day.get(path)
            self.assertEqual(status, 404, path[:40])


if __name__ == "__main__":
    unittest.main()
