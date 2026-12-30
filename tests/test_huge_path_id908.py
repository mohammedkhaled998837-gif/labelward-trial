"""A huge id in the address is a named 404, never a 500.

Every screen address carries a plain whole-number id the program
itself wrote. An id with thousands of digits used to reach int()
in routing, where Python's conversion limit raised ValueError and
the screen answered 500. The id is checked as text first: ASCII
digits only, within the range the database can hold. Anything
else is refused by name with 404 before routing, on reads and
writes alike, and the giant id is not echoed back whole.
"""

import unittest
import urllib.parse

from tests.http_helper import HttpDay

HUGE = "9" * 5000
OVER_INT64 = "9223372036854775808"
ARABIC_DIGITS = "١٢٣"


class HugePathId908Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.addCleanup(self.day.close)
        row, _ = self.day.store.add_labeler("Ana908")
        self.ana = row["id"]

    def assert_named_404(self, status: int, body: str) -> None:
        self.assertEqual(status, 404)
        self.assertIn("not a plain whole-number id", body)
        self.assertNotIn(HUGE, body)
        self.assertLess(len(body), 20000)

    def test_huge_get_ids_are_named_404(self) -> None:
        for path in (
            f"/batch/{HUGE}",
            f"/batch/{HUGE}/items",
            f"/item/{HUGE}",
            f"/assignment/{HUGE}",
            f"/labeler/{HUGE}",
            f"/delivery/{HUGE}/download",
            f"/training/{HUGE}",
            f"/import-report/{HUGE}",
            f"/period-report/{HUGE}.md",
            f"/period-report/{HUGE}.json",
        ):
            with self.subTest(path=path[:30]):
                status, body = self.day.get(path)
                self.assert_named_404(status, body)

    def test_over_int64_and_non_ascii_get_ids_are_named_404(self) -> None:
        for bad in (
            OVER_INT64,
            "9" * 100,
            "0" * 5000 + "1",
            urllib.parse.quote(ARABIC_DIGITS),
        ):
            with self.subTest(bad=bad[:30]):
                status, body = self.day.get(f"/labeler/{bad}")
                self.assert_named_404(status, body)

    def test_huge_post_ids_are_named_404_and_save_nothing(self) -> None:
        for path, fields in (
            (f"/batch/{HUGE}/rename", {"name": "Nope908"}),
            (f"/item/{HUGE}/adjudicate", {"label": "x", "reason": "y"}),
            (f"/assignment/{HUGE}/submit", {"label": "x"}),
            (f"/labelers/{HUGE}/rename", {"name": "Nope908"}),
            (f"/instructions/version/{HUGE}/activate", {}),
        ):
            with self.subTest(path=path[:30]):
                status, body, _ = self.day.post_form(path, fields)
                self.assert_named_404(status, body)
        labeler = self.day.store.get_labeler(self.ana)
        if labeler is None:
            self.fail("labeler vanished after refused posts")
        self.assertEqual(labeler["name"], "Ana908")

    def test_real_and_leading_zero_ids_still_work(self) -> None:
        status, body = self.day.get(f"/labeler/{self.ana}")
        self.assertEqual(status, 200)
        self.assertIn("Ana908", body)
        status, body = self.day.get(f"/labeler/{'0' * 18}{self.ana}")
        self.assertEqual(status, 200)
        self.assertIn("Ana908", body)
        # A plain id that simply does not exist stays a plain 404.
        status, _ = self.day.get("/labeler/999908")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
