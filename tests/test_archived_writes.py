"""An archived batch refuses rework, feedback and note writes.

Worked example first: 2 tasks, Sara and Omar disagree on both and
both are adjudicated, so final 2, unfinished 0 and the batch may be
archived. Before archiving the batch holds rework standing 1 and
withdrawn 1, client feedback standing 1 and withdrawn 1, and item
notes answered 1, open 1 and withdrawn 1. While archived, every
add/correct/withdraw/restore on rework and feedback and every
add/answer/reopen/withdraw/restore on notes is refused naming the
archive, and those counts do not move. Screens and CSV exports stay
readable. After restoring the batch from its archive page, one add
in each of the three succeeds again.
"""

import unittest
from collections.abc import Callable

from labelward.import_csv import parse_csv
from labelward.store_common import StoreError
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class ArchivedWritesTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\nt-1,one\nt-2,two\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "archived-writes", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        sara, _ = self.store.add_labeler("Sara")
        omar, _ = self.store.add_labeler("Omar")
        self.store.assign_batch(batch_id, [sara["id"], omar["id"]], 2)
        self.items = {
            row["external_id"]: row["id"] for row in self.store.list_items(batch_id)
        }
        for external, sara_label, omar_label, final in (
            ("t-1", "positive", "negative", "positive"),
            ("t-2", "negative", "positive", "negative"),
        ):
            for labeler, label in (
                (sara["id"], sara_label),
                (omar["id"], omar_label),
            ):
                assignment = self.store.db.execute(
                    "SELECT id FROM assignments WHERE item_id = ? AND labeler_id = ?",
                    (self.items[external], labeler),
                ).fetchone()
                self.store.submit(int(assignment["id"]), [{"label": label}])
            self.store.adjudicate(
                self.items[external],
                [{"label": final}],
                "lead decision",
                "QA lead",
            )
        store = self.store
        self.rework_open = store.add_rework_queue_item(
            batch_id,
            self.items["t-1"],
            "Omar",
            "2027-01-15",
            "redo t-1",
            "open",
            "QA lead",
        )
        self.rework_gone = store.add_rework_queue_item(
            batch_id,
            self.items["t-2"],
            "Sara",
            "2027-01-15",
            "redo t-2",
            "open",
            "QA lead",
        )
        store.withdraw_rework_queue_item(
            batch_id, self.rework_gone, "not needed", "QA lead"
        )
        self.feedback_open = store.add_client_feedback(
            batch_id,
            "FB-1",
            "2027-01-16",
            "labels look swapped",
            "major",
            "open",
            "QA lead",
        )
        self.feedback_gone = store.add_client_feedback(
            batch_id,
            "FB-2",
            "2027-01-16",
            "typo in summary",
            "minor",
            "open",
            "QA lead",
        )
        store.withdraw_client_feedback(
            batch_id, self.feedback_gone, "recorded twice", "QA lead"
        )
        self.note_answered = store.add_item_note(
            batch_id, "t-1", "Sara", "question", "which label wins?"
        )
        store.answer_item_note(self.note_answered, "the final label", "QA lead")
        self.note_open = store.add_item_note(
            batch_id, "t-2", "Omar", "flag", "text is unclear"
        )
        self.note_gone = store.add_item_note(
            batch_id, "t-1", "Omar", "question", "same as before?"
        )
        store.withdraw_item_note(self.note_gone, "asked already", "QA lead")

    def tearDown(self) -> None:
        self.day.close()

    def counts(self) -> tuple[int, int, int, int, int, int, int]:
        rework = self.store.rework_queue(self.batch_id)
        feedback = self.store.client_feedback(self.batch_id)
        notes = self.store.item_notes(self.batch_id)
        return (
            rework["standing"],
            rework["withdrawn"],
            feedback["standing"],
            feedback["withdrawn"],
            notes["answered_count"],
            notes["open_count"],
            sum(1 for note in notes["notes"] if note["withdrawn_at"]),
        )

    def test_archived_batch_refuses_rework_feedback_note_writes(self) -> None:
        store, batch_id = self.store, self.batch_id
        self.assertEqual(self.counts(), (1, 1, 1, 1, 1, 1, 1))
        store.archive_batch(batch_id, "QA lead", "delivered and closed")
        attempts: list[Callable[[], object]] = [
            lambda: store.add_rework_queue_item(
                batch_id,
                self.items["t-2"],
                "Omar",
                "2027-01-17",
                "redo t-2",
                "open",
                "QA lead",
            ),
            lambda: store.correct_rework_queue_item(
                batch_id,
                self.rework_open,
                self.items["t-1"],
                "Omar",
                "2027-01-15",
                "redo t-1 again",
                "open",
                "note was vague",
                "QA lead",
            ),
            lambda: store.withdraw_rework_queue_item(
                batch_id, self.rework_open, "skip it", "QA lead"
            ),
            lambda: store.restore_rework_queue_item(
                batch_id, self.rework_gone, "needed after all", "QA lead"
            ),
            lambda: store.add_client_feedback(
                batch_id,
                "FB-3",
                "2027-01-17",
                "one more thing",
                "minor",
                "open",
                "QA lead",
            ),
            lambda: store.correct_client_feedback(
                batch_id,
                self.feedback_open,
                "FB-1",
                "2027-01-16",
                "labels look swapped on t-1",
                "major",
                "open",
                "summary was vague",
                "QA lead",
            ),
            lambda: store.withdraw_client_feedback(
                batch_id, self.feedback_open, "not ours", "QA lead"
            ),
            lambda: store.restore_client_feedback(
                batch_id, self.feedback_gone, "it was ours", "QA lead"
            ),
            lambda: store.add_item_note(
                batch_id, "t-2", "Sara", "question", "late question"
            ),
            lambda: store.answer_item_note(self.note_open, "read it again", "QA lead"),
            lambda: store.reopen_item_note(
                self.note_answered, "answer was wrong", "QA lead"
            ),
            lambda: store.withdraw_item_note(self.note_open, "never mind", "QA lead"),
            lambda: store.restore_item_note(
                self.note_gone, "still relevant", "QA lead"
            ),
        ]
        for attempt in attempts:
            with self.assertRaisesRegex(StoreError, "archived"):
                attempt()
        self.assertEqual(self.counts(), (1, 1, 1, 1, 1, 1, 1))
        # Screens and exports stay readable while archived.
        for path in (
            f"/batch/{batch_id}/rework-queue",
            f"/batch/{batch_id}/rework-queue.csv",
            f"/batch/{batch_id}/client-feedback",
            f"/batch/{batch_id}/client-feedback.csv",
            "/item-notes",
            "/item-notes.csv",
        ):
            status, _ = self.day.get(path)
            self.assertEqual(status, 200, path)
        # Restore from the archive page; writes work again.
        status, _, _ = self.day.post_form(
            f"/batch/{batch_id}/archive/restore",
            {"actor": "QA lead", "reason": "client asked for a fix"},
        )
        self.assertIn(status, (200, 303))
        store.add_rework_queue_item(
            batch_id,
            self.items["t-2"],
            "Omar",
            "2027-01-17",
            "redo t-2",
            "open",
            "QA lead",
        )
        store.add_client_feedback(
            batch_id,
            "FB-3",
            "2027-01-17",
            "one more thing",
            "minor",
            "open",
            "QA lead",
        )
        store.add_item_note(batch_id, "t-2", "Sara", "question", "late question")
        self.assertEqual(self.counts(), (2, 1, 2, 1, 1, 2, 1))


if __name__ == "__main__":
    unittest.main()
