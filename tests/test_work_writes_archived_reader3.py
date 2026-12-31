"""Work writes refuse an archived (read-only) batch.

Hand expectation: four finished one-task batches, archived. The
send-back batch's task is excluded after the send-back, because
open rework leaves it unfinished for archiving.
Undoing an adjudication, sending submitted work back (by hand or
below the bar), undoing an acceptance, recalling a send-back,
removing a pending assignment, and accepting all singles must all
refuse naming the archive. Finals stay positive, the submitted
assignment stays submitted, the sent-back assignment stays in
rework, and the pending assignment stays assigned.
"""

import unittest
from collections.abc import Callable

from labelward.import_csv import parse_csv
from labelward.store_common import StoreError
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class WorkWritesArchivedReader3Test(unittest.TestCase):
    def test_work_writes_refuse_archived_batch(self) -> None:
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

        def status(assignment_id: int) -> str:
            row = store.get_assignment(assignment_id)
            assert row is not None
            return str(row["status"])

        def disagreed(name: str) -> tuple[int, int, int]:
            batch_id, item_id = batch(name)
            store.assign_batch(batch_id, [sara["id"], omar["id"]], 1)
            store.submit(assignment(item_id, int(sara["id"])), [{"label": "positive"}])
            omar_assignment = assignment(item_id, int(omar["id"]))
            store.submit(omar_assignment, [{"label": "negative"}])
            store.adjudicate(
                item_id, [{"label": "positive"}], "lead decision", "QA lead"
            )
            return batch_id, item_id, omar_assignment

        # Adjudicated final; Omar matched 0 of 1, below a 100 bar.
        adj_batch, adj_item, adj_omar = disagreed("work-archived-adjudicated")
        store.set_quality_bar(adj_batch, "100", "QA lead")
        store.archive_batch(adj_batch, "QA lead", "finished and filed")

        # Accepted single final.
        acc_batch, acc_item = batch("work-archived-accepted")
        store.assign_batch(acc_batch, [sara["id"]], 0)
        store.submit(assignment(acc_item, int(sara["id"])), [{"label": "positive"}])
        store.accept_single(acc_item, "QA lead", "single checked")
        store.archive_batch(acc_batch, "QA lead", "finished and filed")

        # Send-back already open on an adjudicated final; the open
        # send-back leaves the task unfinished, so exclude it before
        # archiving.
        rec_batch, rec_item, rec_omar = disagreed("work-archived-recall")
        store.request_rework(rec_omar, "label swapped", "QA lead")
        store.exclude_item(rec_item, "client withdrew", "QA lead")
        store.archive_batch(rec_batch, "QA lead", "finished and filed")

        # Pending assignment on an excluded task.
        pen_batch, pen_item = batch("work-archived-pending")
        store.assign_batch(pen_batch, [sara["id"]], 0)
        pen_assignment = assignment(pen_item, int(sara["id"]))
        store.exclude_item(pen_item, "client withdrew", "QA lead")
        store.archive_batch(pen_batch, "QA lead", "finished and filed")

        writes: list[Callable[[], object]] = [
            lambda: store.undo_adjudication(adj_item, "QA lead"),
            lambda: store.request_rework(adj_omar, "label swapped", "QA lead"),
            lambda: store.send_back_below_bar(adj_batch, "below bar", "QA lead"),
            lambda: store.undo_accept_single(acc_item, "QA lead"),
            lambda: store.recall_rework(rec_omar, "QA lead"),
            lambda: store.remove_assignment(pen_assignment),
            lambda: store.accept_all_singles(pen_batch, "QA lead", "checked"),
        ]
        for write in writes:
            with self.assertRaises(StoreError) as caught:
                write()
            self.assertIn("archived", str(caught.exception))

        for item_id in (adj_item, acc_item):
            final = store.item_state(item_id)["final"]
            assert final is not None
            self.assertEqual(final["label"], "positive")
        self.assertEqual(status(adj_omar), "submitted")
        self.assertEqual(status(rec_omar), "rework")
        self.assertEqual(status(pen_assignment), "pending")


if __name__ == "__main__":
    unittest.main()
