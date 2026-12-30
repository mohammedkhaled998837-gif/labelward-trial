"""Missing-labeler note respects the statement period (real-day).

Hand expectation first. January 2027 statement. Sara joined
2026-11-01 and left mid-period 2027-01-15: she worked part of
the period, so with no entry she is owed and must be named
missing. Mona joined 2027-02-01, after the period: named with
"joined 2027-02-01, after this period", never vanished.
Omar left 2026-12-20, before the period: not missing. Layla joined
2026-12-01, still here, and has no entry: named missing. So the
missing list is exactly
[Layla, Mona (joined 2027-02-01, after this period), Sara].
"""

import unittest

from tests.http_helper import HttpDay


class MissingLabelersPeriodTest(unittest.TestCase):
    def test_missing_only_labelers_present_in_period(self) -> None:
        day = HttpDay()
        try:
            store = day.store
            sara, _ = store.add_labeler("Sara", joined_date="2026-11-01")
            store.mark_labeler_left(
                sara["id"], "moved away", "QA lead", left_date="2027-01-15"
            )
            store.add_labeler("Mona", joined_date="2027-02-01")
            omar, _ = store.add_labeler("Omar", joined_date="2026-10-01")
            store.mark_labeler_left(
                omar["id"], "contract ended", "QA lead", left_date="2026-12-20"
            )
            store.add_labeler("Layla", joined_date="2026-12-01")
            statement_id = store.create_wage_statement(
                "2027-01-01", "2027-01-31", "EGP", "2", created_by="QA lead"
            )
            self.assertEqual(
                store.wage_statement_missing_labelers(statement_id),
                ["Layla", "Mona (joined 2027-02-01, after this period)", "Sara"],
            )
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
