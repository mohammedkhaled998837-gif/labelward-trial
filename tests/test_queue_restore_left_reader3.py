"""Reader 3: restoring an open queue entry cannot resurrect
pending work for a labeler who has since left.

Hand expectation: t-1 Sara positive / Omar negative, final
positive; t-2 Sara negative / Omar positive, final negative, so
both are rework candidates. An open rework entry for Sara on t-1
is withdrawn while she is still on the team; Sara then leaves on
2026-12-15 (moved away). Restoring it is refused naming her and
the left date, and the queue still stands at exactly Omar's one
done entry (standing 1, open 0, done 1) -- the same refusal
adding new queue work for her already gives. Omar's open entry
on t-1, withdrawn and restored, records again: standing 2,
open 1, done 1.
"""

import unittest

from labelward.import_csv import parse_csv
from labelward.store import Store
from labelward.store_common import StoreError

LABELS = ["positive", "negative"]


class QueueRestoreLeftReader3Test(unittest.TestCase):
    def test_restore_open_queue_entry_for_left_labeler_refused(self) -> None:
        store = Store(":memory:")
        try:
            result = parse_csv("id,text\nt-1,one\nt-2,two\n", LABELS)
            self.assertFalse(result["errors"])
            batch_id, _ = store.create_batch_from_import(
                "queue-batch", "classification", LABELS, "csv", result
            )
            assert isinstance(batch_id, int)
            sara, _ = store.add_labeler("Sara", joined_date="2026-11-01")
            omar, _ = store.add_labeler("Omar", joined_date="2026-11-01")
            store.assign_batch(batch_id, [sara["id"], omar["id"]], 2)
            items = {
                row["external_id"]: row["id"] for row in store.list_items(batch_id)
            }
            answers = {
                "t-1": ("positive", "negative"),
                "t-2": ("negative", "positive"),
            }
            for external, (sara_label, omar_label) in answers.items():
                for labeler, label in (
                    (sara["id"], sara_label),
                    (omar["id"], omar_label),
                ):
                    assignment = store.db.execute(
                        "SELECT id FROM assignments "
                        "WHERE item_id = ? AND labeler_id = ?",
                        (items[external], labeler),
                    ).fetchone()
                    store.submit(int(assignment["id"]), [{"label": label}])
            for external, final in (("t-1", "positive"), ("t-2", "negative")):
                store.adjudicate(
                    items[external], [{"label": final}], "lead decision", "QA lead"
                )

            sara_open = store.add_rework_queue_item(
                batch_id,
                items["t-1"],
                "Sara",
                "2026-12-14",
                "redo t-1 against the final",
                "open",
                "QA lead",
            )
            store.add_rework_queue_item(
                batch_id,
                items["t-2"],
                "Omar",
                "2026-12-14",
                "redo t-2 against the final",
                "done",
                "QA lead",
                done_date="2026-12-14",
                done_by="Omar",
                done_note="redone and checked",
            )
            store.withdraw_rework_queue_item(
                batch_id, sara_open, "shift cancelled", "QA lead"
            )
            store.mark_labeler_left(
                sara["id"], "moved away", "QA lead", left_date="2026-12-15"
            )
            with self.assertRaises(StoreError) as caught:
                store.restore_rework_queue_item(
                    batch_id, sara_open, "shift is back", "QA lead"
                )
            self.assertIn("Sara", str(caught.exception))
            self.assertIn("2026-12-15", str(caught.exception))
            report = store.rework_queue(batch_id)
            self.assertEqual(
                (report["standing"], report["open"], report["done"]), (1, 0, 1)
            )

            omar_open = store.add_rework_queue_item(
                batch_id,
                items["t-1"],
                "Omar",
                "2026-12-16",
                "redo t-1 in her place",
                "open",
                "QA lead",
            )
            store.withdraw_rework_queue_item(
                batch_id, omar_open, "filed twice", "QA lead"
            )
            store.restore_rework_queue_item(
                batch_id, omar_open, "needed again", "QA lead"
            )
            report = store.rework_queue(batch_id)
            self.assertEqual(
                (report["standing"], report["open"], report["done"]), (2, 1, 1)
            )
        finally:
            store.close()
