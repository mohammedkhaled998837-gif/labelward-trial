"""The adjudication expected-token must reach the screen.

The store could refuse a stale-page adjudication, but the item page
never rendered the token, so concurrent/stale adjudications from the
screen all saved and the last writer silently won. The form must
carry the token, a stale token must be refused naming the current
final, and a screen POST with no token at all must not overwrite.
"""

import re
import unittest
from collections.abc import Callable

from labelward.store import Store
from labelward.store_batches_types import ItemRow
from labelward.store_quality_agreement import FinalRow
from tests.http_helper import HttpDay
from tests.test_breaker_fixes import seed as _seed_untyped

# Sibling helper is not annotated yet; name its real contract.
seed: Callable[[Store], int | None] = _seed_untyped


class AdjudicationTokenScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        batch_id = seed(self.day.store)
        if batch_id is None:
            self.fail("seed import created no batch")
        self.batch_id: int = batch_id
        self.item: ItemRow = self.day.store.list_items(self.batch_id)[4]  # task 5
        self.path = f"/item/{self.item['id']}"

    def tearDown(self) -> None:
        self.day.close()

    def token_on_page(self) -> str:
        status, page = self.day.get(self.path)
        self.assertEqual(status, 200)
        match = re.search(r'name="expected" value="([^"]+)"', page)
        if match is None:
            self.fail("item page renders no expected-token field")
        return match.group(1)

    def adjudicate(
        self, label: str, reason: str, adjudicator: str, expected_marker: str | None
    ) -> tuple[int, str, str | None]:
        fields = {"final_label": label, "reason": reason, "adjudicator": adjudicator}
        if expected_marker is not None:
            fields["expected"] = expected_marker
        return self.day.post_form(f"{self.path}/adjudicate", fields, referer=self.path)

    def final(self) -> FinalRow:
        final = self.day.store.item_state(self.item["id"])["final"]
        if final is None:
            self.fail("item has no final label")
        return final

    def test_form_carries_token_and_stale_token_refused_named(self) -> None:
        token = self.token_on_page()
        _, _, location = self.adjudicate(
            "negative", "First lead decision.", "Lead One", token
        )
        _, page = self.day.follow(location)
        self.assertIn("Adjudication saved", page)
        self.assertEqual(self.final()["label"], "negative")

        # Same (now stale) page token, different decision: refused,
        # naming the current final and who set it; nothing changes.
        _, _, location = self.adjudicate(
            "neutral", "Second lead, stale page.", "Lead Two", token
        )
        _, page = self.day.follow(location)
        self.assertIn("Not saved", page)
        self.assertIn("negative", page)
        self.assertIn("Lead One", page)
        self.assertEqual(self.final()["label"], "negative")
        self.assertEqual(self.final()["by"], "Lead One")

    def test_missing_token_post_cannot_overwrite(self) -> None:
        token = self.token_on_page()
        self.adjudicate("negative", "First lead decision.", "Lead One", token)
        _, _, location = self.adjudicate(
            "positive", "Overwrite with no token.", "Other Lead", None
        )
        _, page = self.day.follow(location)
        self.assertIn("Not saved", page)
        self.assertIn("negative", page)
        self.assertEqual(self.final()["label"], "negative")
        self.assertEqual(self.final()["by"], "Lead One")

    def test_fresh_token_after_reload_can_change_with_reason(self) -> None:
        token = self.token_on_page()
        self.adjudicate("negative", "First lead decision.", "Lead One", token)
        fresh = self.token_on_page()
        self.assertNotEqual(fresh, token)
        _, _, location = self.adjudicate(
            "neutral", "Changed after seeing the current final.", "Lead Two", fresh
        )
        _, page = self.day.follow(location)
        self.assertIn("Adjudication saved", page)
        self.assertEqual(self.final()["label"], "neutral")
        self.assertEqual(self.final()["by"], "Lead Two")


if __name__ == "__main__":
    unittest.main()
