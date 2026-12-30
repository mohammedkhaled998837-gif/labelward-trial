"""Archive a finished batch read-only, restore it from the screen.

Worked example first: 4 tasks; Sara and Omar agree on 3, the
fourth is excluded. Final 3 + excluded 1 = 4, unfinished 0, so the
batch is finished and may be archived. A second batch with 2
unlabeled tasks has unfinished 2 and archive is refused naming 2.
While archived, assign/submit/rename/exclude are refused naming
archived and counts do not move; the batch page, archive page and
CSV stay readable with 4/3/1/0. Restore needs actor and reason;
after restore, rename works again.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from labelward.store_common import StoreError
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class BatchArchiveTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.sara, _ = self.store.add_labeler("Sara")
        self.omar, _ = self.store.add_labeler("Omar")
        lines = ["id,text"] + [f"t-{i},message {i}" for i in range(4)]
        result = parse_csv("\n".join(lines) + "\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "archive-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        self.store.assign_batch(batch_id, [self.sara["id"], self.omar["id"]], 4)
        for labeler in (self.sara, self.omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                if assignment["external_id"] != "t-3":
                    self.store.submit(assignment["id"], [{"label": "positive"}])
        items = self.store.list_items(batch_id)
        self.store.exclude_item(items[3]["id"], "duplicate", "QA lead")

    def tearDown(self) -> None:
        self.day.close()

    def test_archive_finished_batch_read_only_and_restore(self) -> None:
        state = self.store.batch_archive_state(self.batch_id)
        self.assertEqual(
            (
                state["tasks"],
                state["final"],
                state["excluded"],
                state["unfinished"],
                state["archived"],
            ),
            (4, 3, 1, 0, False),
        )
        with self.assertRaises(StoreError):
            self.store.archive_batch(self.batch_id, "", "done")
        with self.assertRaises(StoreError):
            self.store.archive_batch(self.batch_id, "QA lead", " ")
        status, _, location = self.day.post_form(
            f"/batch/{self.batch_id}/archive",
            {"actor": "QA lead", "reason": "delivered and closed"},
        )
        self.assertIn(status, (200, 303))
        self.assertTrue(location is None or "archive" in location)
        state = self.store.batch_archive_state(self.batch_id)
        self.assertTrue(state["archived"])
        self.assertEqual(state["archived_by"], "QA lead")
        # Read-only: mutations refused naming archived, nothing moves.
        with self.assertRaisesRegex(StoreError, "archived"):
            self.store.assign_batch(self.batch_id, [self.sara["id"]], 1)
        with self.assertRaisesRegex(StoreError, "archived"):
            self.store.rename_batch(self.batch_id, "new name", "QA lead")
        items = self.store.list_items(self.batch_id)
        with self.assertRaisesRegex(StoreError, "archived"):
            self.store.exclude_item(items[0]["id"], "late", "QA lead")
        mine = self.store.assignments_for_labeler(self.sara["id"])
        with self.assertRaisesRegex(StoreError, "archived"):
            self.store.submit(mine[0]["id"], [{"label": "negative"}])
        with self.assertRaisesRegex(StoreError, "archived"):
            self.store.archive_batch(self.batch_id, "QA lead", "again")
        # Screens and export stay readable with the hand counts.
        status, page = self.day.get(f"/batch/{self.batch_id}/archive")
        self.assertEqual(status, 200)
        self.assertIn("Archived", page)
        self.assertIn("QA lead", page)
        status, raw = self.day.get(f"/batch/{self.batch_id}/archive.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1)
        self.assertEqual(
            (
                rows[0]["tasks"],
                rows[0]["final"],
                rows[0]["excluded"],
                rows[0]["unfinished"],
                rows[0]["archived"],
            ),
            ("4", "3", "1", "0", "yes"),
        )
        status, _ = self.day.get(f"/batch/{self.batch_id}")
        self.assertEqual(status, 200)
        # Restore from the screen, then work is possible again.
        status, _, _ = self.day.post_form(
            f"/batch/{self.batch_id}/archive/restore",
            {"actor": "QA lead", "reason": "client asked for a fix"},
        )
        self.assertIn(status, (200, 303))
        self.assertFalse(self.store.batch_archive_state(self.batch_id)["archived"])
        self.store.rename_batch(self.batch_id, "archive-batch-2", "QA")
        with self.assertRaisesRegex(StoreError, "not archived"):
            self.store.restore_batch(self.batch_id, "QA lead", "again")

    def test_unfinished_batch_refused(self) -> None:
        result = parse_csv("id,text\nu-1,a\nu-2,b\n", LABELS)
        batch_id, _ = self.store.create_batch_from_import(
            "open-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        with self.assertRaisesRegex(StoreError, "2 unfinished"):
            self.store.archive_batch(batch_id, "QA lead", "too early")
        self.assertFalse(self.store.batch_archive_state(batch_id)["archived"])


if __name__ == "__main__":
    unittest.main()
