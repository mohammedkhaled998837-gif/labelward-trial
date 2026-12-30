"""The ten batch-scoped `_row` lookups keep their exact refusals.

Each wrapper delegates to the shared `batch_row` helper with its own
verbatim SQL and label, so a missing id in any of the ten modules
still refuses with the same byte-exact message as before the dedup:
"<label> 999999 not found in this batch; nothing was changed".
The helper itself returns the found row, refuses an existing id
asked for under the wrong batch with the same message, and carries
extra aliased columns from a JOIN-shaped query (the `_ack_row`
shape).
"""

import sqlite3
import unittest

from labelward.importers import parse_csv
from labelward.store import Store, StoreError
from labelward.store_row_lookup import batch_row

# (private wrapper name, label in its refusal) for the eight
# members that keep a wrapper. The two queue members share
# QueueStoreMixin._queue_checked_row instead (QUEUE_MEMBERS).
MEMBERS = [
    ("_calibration_row", "calibration entry"),
    ("_feedback_row", "feedback item"),
    ("_checklist_row", "checklist item"),
    ("_ack_row", "acknowledgement"),
    ("_version_row", "guideline version"),
    ("_gate_row", "quality gate"),
    ("_target_row", "review target"),
    ("_entry_row", "review packet"),
]

# (entry-lookup SQL verbatim from the queue module, label) for
# the two queues, tried through the shared _queue_checked_row.
QUEUE_MEMBERS = [
    (
        "SELECT * FROM rework_queue_items WHERE id = ? AND batch_id = ?",
        "rework queue entry",
    ),
    (
        "SELECT * FROM span_review_items WHERE id = ? AND batch_id = ?",
        "span review entry",
    ),
]


class BatchRowLookupTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)

    def test_missing_id_message_byte_exact_per_member(self) -> None:
        for name, label in MEMBERS:
            with self.subTest(member=name):
                lookup = getattr(self.store, name)
                with self.assertRaises(StoreError) as caught:
                    lookup(1, 999999)
                self.assertEqual(
                    str(caught.exception),
                    f"{label} 999999 not found in this batch; nothing was changed",
                )

    def test_queue_members_shared_lookup_message_byte_exact(self) -> None:
        result = parse_csv("id,text\n1,one\n", ["positive", "negative"])
        assert not result["errors"], result["errors"]
        batch_id, _ = self.store.create_batch_from_import(
            "queues", "classification", ["positive", "negative"], "csv", result
        )
        for sql, label in QUEUE_MEMBERS:
            with self.subTest(member=label):
                with self.assertRaises(StoreError) as caught:
                    self.store._queue_checked_row(sql, label, int(batch_id), 999999)
                self.assertEqual(
                    str(caught.exception),
                    f"{label} 999999 not found in this batch; nothing was changed",
                )

    def test_helper_found_wrong_batch_and_join_columns(self) -> None:
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.row_factory = sqlite3.Row
        db.execute("CREATE TABLE entries (id INTEGER, batch_id INTEGER, note TEXT)")
        db.execute(
            "CREATE TABLE versions (id INTEGER, batch_id INTEGER, effective_date TEXT)"
        )
        db.execute("INSERT INTO entries VALUES (7, 3, 'kept')")
        db.execute("INSERT INTO versions VALUES (7, 3, '2026-01-01')")

        found = batch_row(
            db,
            "SELECT * FROM entries WHERE id = ? AND batch_id = ?",
            "entry",
            entry_id=7,
            batch_id=3,
        )
        self.assertEqual(found["note"], "kept")

        with self.assertRaises(StoreError) as caught:
            batch_row(
                db,
                "SELECT * FROM entries WHERE id = ? AND batch_id = ?",
                "entry",
                entry_id=7,
                batch_id=4,
            )
        self.assertEqual(
            str(caught.exception),
            "entry 7 not found in this batch; nothing was changed",
        )

        joined = batch_row(
            db,
            "SELECT e.*, v.effective_date AS version_effective_date "
            "FROM entries e JOIN versions v ON v.id = e.id "
            "WHERE e.id = ? AND v.batch_id = ?",
            "entry",
            entry_id=7,
            batch_id=3,
        )
        self.assertEqual(joined["version_effective_date"], "2026-01-01")


if __name__ == "__main__":
    unittest.main()
