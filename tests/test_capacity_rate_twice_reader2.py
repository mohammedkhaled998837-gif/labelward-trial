"""One labeler, one daily rate: two typed rates refuse, not pick one.

By hand: ``rate_01=5`` and ``rate_1=9`` name the same labeler 1
with two different daily rates, so no forecast can honestly choose
between 5 and 9 a day; the answer is a named refusal (400), not a
forecast at whichever spelling came last. The same-name form
``rate_1=5&rate_1=9`` is likewise refused by name. A rate id of
5000 nines cannot exist, so it
is refused by name too, not a 500 from int() past the digit limit.
A single ordinary rate is untouched: on a missing batch it still
answers the ordinary 404.
"""

import unittest

from tests.http_helper import HttpDay


class CapacityRateTwiceTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()

    def tearDown(self) -> None:
        self.day.close()

    def test_two_rates_for_one_labeler_refuse(self) -> None:
        for query in ("rate_01=5&rate_1=9", "rate_1=5&rate_1=9"):
            status, page = self.day.get(
                f"/batch/1/capacity.csv?start=2027-01-04&{query}"
            )
            self.assertEqual(status, 400, query)
            self.assertTrue("twice" in page or "more than once" in page, page)
        huge = "9" * 5000
        status, page = self.day.get(
            f"/batch/1/capacity.csv?start=2027-01-04&rate_{huge}=5"
        )
        self.assertEqual(status, 400)
        self.assertIn("5000", page)
        self.assertNotIn(huge, page)
        status, _ = self.day.get("/batch/999999/capacity?start=2027-01-04&rate_1=5")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
