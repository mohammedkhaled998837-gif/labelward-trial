"""Admin writes refuse an archived (read-only) batch.

Hand expectation: three finished one-task batches, archived.
Un-excluding the excluded task, withdrawing the submitted label on
an excluded task, and editing the open rework note on an
adjudicated task (excluded after the send-back, because open
rework leaves it unfinished for archiving) must all refuse naming
the archive. The task stays excluded (so the archived batch still
has no unfinished task), the assignment stays submitted, and the
rework note keeps its original wording.
"""

import unittest
from collections.abc import Callable

from labelward.import_csv import parse_csv
from labelward.store_common import StoreError
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class AdminWritesArchivedReader1Test(unittest.TestCase):
    def test_admin_writes_refuse_archived_batch(self) -> None:
        day = HttpDay()
        self.addCleanup(day.close)
        store = day.store
        sara, _ = store.add_labeler("Sara")
        omar, _ = store.add_labeler("Omar")

        def batch(name: str) -> tuple[int, int]:
            result = parse_csv("id,text\nt-1,one\n", LABELS)
            self.assertFalse(result["errors"])
            batch_id, _ = store.create_batch_from_import(
                name, "classification", LABELS, "csv", result
            )
            assert isinstance(batch_id, int)
            return batch_id, int(store.list_items(batch_id)[0]["id"])

        def assignment(item_id: int, labeler_id: int) -> int:
            row = store.db.execute(
                "SELECT id FROM assignments WHERE item_id = ? AND labeler_id = ?",
                (item_id, labeler_id),
            ).fetchone()
            assert row is not None
            return int(row["id"])

        # Excluded task, archived.
        exc_batch, exc_item = batch("admin-archived-excluded")
        store.exclude_item(exc_item, "client withdrew", "QA lead")
        store.archive_batch(exc_batch, "QA lead", "finished and filed")

        # Submitted label on an excluded task, archived.
        sub_batch, sub_item = batch("admin-archived-submitted")
        store.assign_batch(sub_batch, [sara["id"]], 0)
        sub_assignment = assignment(sub_item, int(sara["id"]))
        store.submit(sub_assignment, [{"label": "positive"}])
        store.exclude_item(sub_item, "client withdrew", "QA lead")
        store.archive_batch(sub_batch, "QA lead", "finished and filed")

        # Open rework note on an adjudicated final; the open send-back
        # leaves the task unfinished, so exclude it before archiving.
        rew_batch, rew_item = batch("admin-archived-rework")
        store.assign_batch(rew_batch, [sara["id"], omar["id"]], 1)
        store.submit(assignment(rew_item, int(sara["id"])), [{"label": "positive"}])
        rew_assignment = assignment(rew_item, int(omar["id"]))
        store.submit(rew_assignment, [{"label": "negative"}])
        store.adjudicate(rew_item, [{"label": "positive"}], "lead decision", "QA lead")
        store.request_rework(rew_assignment, "label swapped", "QA lead")
        store.exclude_item(rew_item, "client withdrew", "QA lead")
        store.archive_batch(rew_batch, "QA lead", "finished and filed")

        writes: list[Callable[[], object]] = [
            lambda: store.unexclude_item(exc_item, "QA lead"),
            lambda: store.withdraw_label(sub_assignment, "QA lead"),
            lambda: store.edit_rework_note(rew_assignment, "changed note", "QA lead"),
        ]
        for write in writes:
            with self.assertRaises(StoreError) as caught:
                write()
            self.assertIn("archived", str(caught.exception))

        self.assertEqual(store.batch_archive_state(exc_batch)["unfinished"], 0)
        submitted = store.get_assignment(sub_assignment)
        assert submitted is not None
        self.assertEqual(submitted["status"], "submitted")
        reworked = store.get_assignment(rew_assignment)
        assert reworked is not None
        assert reworked["open_rework"] is not None
        self.assertEqual(reworked["open_rework"]["reason"], "label swapped")


if __name__ == "__main__":
    unittest.main()
