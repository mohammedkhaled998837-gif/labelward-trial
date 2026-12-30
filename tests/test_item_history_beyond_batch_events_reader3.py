"""Task history reads the whole batch log, not its newest slice.

Worked example: one task is assigned and submitted, recording a
"submitted" event for that task. The batch is then renamed 205
times, so the newest 200 batch events are renames only and the
submitted event is older than all of them. The task page's history
must still show that submitted event; it must not claim the task
has no events yet.
"""

import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class ItemHistoryBeyondBatchEventsReader3Test(unittest.TestCase):
    def test_task_history_survives_205_later_batch_events(self) -> None:
        day = HttpDay()
        self.addCleanup(day.close)
        store = day.store
        sara, _ = store.add_labeler("Sara")
        result = parse_csv("id,text\nt-1,one\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = store.create_batch_from_import(
            "History reader3 start", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        item_id = int(store.list_items(batch_id)[0]["id"])
        store.assign_batch(batch_id, [sara["id"]], 0)
        row = store.db.execute(
            "SELECT id FROM assignments WHERE item_id = ?", (item_id,)
        ).fetchone()
        assert row is not None
        store.submit(int(row["id"]), [{"label": "positive"}])
        for turn in range(205):
            store.rename_batch(
                batch_id,
                "History reader3 even" if turn % 2 == 0 else "History reader3 odd",
                "QA lead",
            )

        status, page = day.get(f"/item/{item_id}")
        self.assertEqual(status, 200)
        history = page.split("<h2>Task history</h2>", 1)[1]
        self.assertIn("submitted", history)
        self.assertNotIn("No events yet.", history)


if __name__ == "__main__":
    unittest.main()
