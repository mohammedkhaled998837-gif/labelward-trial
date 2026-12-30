"""Refusal landing page and Deliver counts."""

import unittest

from labelward.importers import parse_csv
from tests.http_helper import HttpDay


class MonthObservationTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        result = parse_csv(
            "id,text\n1,first\n2,second\n",
            ["positive", "negative"],
            "classification",
        )
        self.batch_id, _ = self.day.store.create_batch_from_import(
            "obs",
            "classification",
            ["positive", "negative"],
            "csv",
            result,
        )

    def tearDown(self) -> None:
        self.day.close()

    def test_assign_to_left_labeler_refusal_stays_on_batch_page(self) -> None:
        omar, _ = self.day.store.add_labeler("Omar")
        self.day.store.mark_labeler_left(omar["id"], "left the team", "QA lead")
        status, _, location = self.day.post_form(
            f"/batch/{self.batch_id}/assign",
            {"labeler_id": [str(omar["id"])], "overlap_count": "0"},
        )
        self.assertEqual(status, 303)
        if location is None:
            self.fail("assign refusal did not redirect")
        self.assertTrue(location.startswith(f"/batch/{self.batch_id}?err="), location)
        _, page = self.day.follow(location)
        self.assertIn("left the team", page)
        self.assertIn("Assignment", page)

    def test_deliver_page_counts_excluded_separately_from_blocked(self) -> None:
        items = self.day.store.list_items(self.batch_id)
        self.day.store.exclude_item(items[0]["id"], "duplicate message", "QA lead")
        status, page = self.day.get(f"/batch/{self.batch_id}/deliver")
        self.assertEqual(status, 200)
        self.assertIn(
            "Imported 2 = deliverable now 0 + blocked 1 + excluded 1",
            page,
        )
        self.assertIn("Excluded tasks", page)
        self.assertIn("duplicate message", page)


if __name__ == "__main__":
    unittest.main()
