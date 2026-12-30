"""A typo'd left date can be corrected from the Labelers screen.

Hand example (real-day, employee leaving mid-period): Sara joined
2027-01-01 and left mid-January; the lead typed her left date as
2027-01-16 when she really left 2027-01-15. The correction form
on the roster screen carries the recorded 2027-01-16, and
correcting it to 2027-01-15 keeps her recorded as left with the
same reason and recorder. Blank is refused and changes nothing;
a left date before her joined date (2026-12-31) is refused naming
both dates; correcting the left date of an active labeler is
refused by name.
"""

import unittest

from tests.http_helper import HttpDay


class LeftDateCorrectTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()

    def tearDown(self) -> None:
        self.day.close()

    def test_correct_left_date_from_screen(self) -> None:
        day = self.day
        day.post_form("/labelers", {"name": "Sara", "joined_date": "2027-01-01"})
        day.post_form("/labelers", {"name": "Mona", "joined_date": "2027-01-01"})
        sara = next(r for r in day.store.list_labelers() if r["name"] == "Sara")
        mona = next(r for r in day.store.list_labelers() if r["name"] == "Mona")
        day.post_form(
            f"/labelers/{sara['id']}/left",
            {
                "reason": "moved abroad",
                "recorded_by": "Lead",
                "left_date": "2027-01-16",
            },
        )

        # The correction form is on the roster screen, prefilled
        # with the recorded left date.
        status, page = day.get("/labelers")
        self.assertEqual(status, 200)
        self.assertIn(f"/labelers/{sara['id']}/left-date", page)
        self.assertIn('name="left_date" type="date" required value="2027-01-16"', page)

        # Blank is refused; nothing changes.
        day.post_form(f"/labelers/{sara['id']}/left-date", {"left_date": ""})
        row = day.store.get_labeler(sara["id"])
        assert row is not None
        self.assertEqual(row["left_date"], "2027-01-16")

        # Before the joined date is refused; nothing changes.
        day.post_form(f"/labelers/{sara['id']}/left-date", {"left_date": "2026-12-31"})
        row = day.store.get_labeler(sara["id"])
        assert row is not None
        self.assertEqual(row["left_date"], "2027-01-16")

        # An active labeler has no left date to correct.
        day.post_form(f"/labelers/{mona['id']}/left-date", {"left_date": "2027-01-15"})
        row = day.store.get_labeler(mona["id"])
        assert row is not None
        self.assertEqual(row["status"], "active")
        self.assertIsNone(row["left_date"])

        # The real correction: 2027-01-15, still left, same
        # reason and recorder.
        status, _, _ = day.post_form(
            f"/labelers/{sara['id']}/left-date", {"left_date": "2027-01-15"}
        )
        self.assertIn(status, (200, 303))
        row = day.store.get_labeler(sara["id"])
        assert row is not None
        self.assertEqual(row["left_date"], "2027-01-15")
        self.assertEqual(row["status"], "left")
        self.assertEqual(row["left_reason"], "moved abroad")
        self.assertEqual(row["left_by"], "Lead")


if __name__ == "__main__":
    unittest.main()
