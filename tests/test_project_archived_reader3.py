"""Project writes refuse an archived (read-only) batch.

Hand expectation: one batch in project Alpha, its only task
excluded, batch archived. Assigning it to Beta, merging Beta into
Alpha (which would move the archived batch), and unmerging after a
pre-archive merge must all refuse naming the archive, and the batch
stays in Alpha exactly. Assigning a nonexistent batch to a new
project name must not create that project either.
"""

import unittest

from labelward.import_csv import parse_csv
from labelward.store_common import StoreError
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class ProjectArchivedReader3Test(unittest.TestCase):
    def test_project_writes_refuse_archived_batch(self) -> None:
        day = HttpDay()
        self.addCleanup(day.close)
        store = day.store
        result = parse_csv("id,text\nt-1,one\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = store.create_batch_from_import(
            "project-archived", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        alpha = store.create_project("Alpha", "Lead")
        beta = store.create_project("Beta", "Lead")
        store.assign_batch_project(
            batch_id, f"existing:{beta['id']}", "Lead", "grouping"
        )
        # Merge before archiving, so unmerge would move the batch.
        store.merge_projects(beta["id"], alpha["id"], "Lead", "one project")
        batch = store.get_batch(batch_id)
        assert batch is not None
        self.assertEqual(batch["project_name"], "Alpha")
        for item in store.list_items(batch_id):
            store.exclude_item(item["id"], "client withdrew", "Lead")
        store.archive_batch(batch_id, "Lead", "finished and filed")

        with self.assertRaises(StoreError) as caught:
            store.assign_batch_project(
                batch_id, f"existing:{alpha['id']}", "Lead", "move"
            )
        self.assertIn("archived", str(caught.exception))
        with self.assertRaises(StoreError) as caught:
            store.assign_batch_project(batch_id, "new:Gamma", "Lead", "move")
        self.assertIn("archived", str(caught.exception))
        with self.assertRaises(StoreError) as caught:
            store.unmerge_project(beta["id"], "Lead", "split again")
        self.assertIn("archived", str(caught.exception))
        with self.assertRaises(StoreError):
            store.assign_batch_project(999999, "new:Delta", "Lead", "move")

        # A second archived batch still in its own project: merging
        # that project away would move the archived batch.
        result = parse_csv("id,text\nt-2,two\n", LABELS)
        other_id, _ = store.create_batch_from_import(
            "project-archived-2", "classification", LABELS, "csv", result
        )
        assert isinstance(other_id, int)
        delta = store.create_project("Delta", "Lead")
        store.assign_batch_project(
            other_id, f"existing:{delta['id']}", "Lead", "grouping"
        )
        for item in store.list_items(other_id):
            store.exclude_item(item["id"], "client withdrew", "Lead")
        store.archive_batch(other_id, "Lead", "finished and filed")
        with self.assertRaises(StoreError) as caught:
            store.merge_projects(delta["id"], alpha["id"], "Lead", "one project")
        self.assertIn("archived", str(caught.exception))
        other = store.get_batch(other_id)
        assert other is not None
        self.assertEqual(other["project_name"], "Delta")

        batch = store.get_batch(batch_id)
        assert batch is not None
        self.assertEqual(batch["project_name"], "Alpha")
        self.assertEqual(
            [row["name"] for row in store.list_projects()],
            ["Alpha", "Beta", "Delta"],
        )
        beta_row = store.get_project(beta["id"])
        assert beta_row is not None
        self.assertEqual(beta_row["merged_into_id"], alpha["id"])


if __name__ == "__main__":
    unittest.main()
