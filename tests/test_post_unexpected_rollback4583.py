"""An unexpected POST failure must not strand a partial write.

Example: a forced labeler insert for Ghost4583 raises
RuntimeError after the row is written inside the store transaction.
The screen must answer 500 naming the error and saying nothing from
the unfinished transaction was saved (the internal error text
stays in the log, sheet 6112), Ghost4583 must be absent, and a
following Ben4583 post must succeed, leaving exactly one labeler.
"""

import unittest
from unittest.mock import patch

from labelward.store import Store
from labelward.store_batches_labelers import LabelerRow
from tests.http_helper import HttpDay


class PostUnexpectedRollback4583Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.addCleanup(self.day.close)
        self.store = self.day.store

    def test_unexpected_post_error_rolls_back_and_screen_recovers(self) -> None:
        def boom(
            store: Store, name: str, joined_date: str | None = None
        ) -> tuple[LabelerRow, bool]:
            with store._immediate("adding a labeler"):
                store.db.execute(
                    "INSERT INTO labelers (name, created_at, joined_date) "
                    "VALUES (?, ?, ?)",
                    (name, "2026-12-30T00:00:00+00:00", joined_date),
                )
                raise RuntimeError("boom4583")

        with patch.object(Store, "add_labeler", boom):
            status, body, _ = self.day.post_form("/labelers", {"name": "Ghost4583"})

        self.assertEqual(status, 500)
        self.assertNotIn("boom4583", body)
        self.assertIn("Reference: ", body)
        self.assertIn("nothing from the unfinished transaction was saved", body)
        self.assertFalse(self.store.db.in_transaction)
        self.assertEqual([row["name"] for row in self.store.list_labelers()], [])

        status, _, location = self.day.post_form("/labelers", {"name": "Ben4583"})
        self.assertEqual(status, 303)
        self.assertIsNotNone(location)
        self.assertNotIn("err=", location or "")
        self.assertEqual(
            [row["name"] for row in self.store.list_labelers()], ["Ben4583"]
        )


if __name__ == "__main__":
    unittest.main()
