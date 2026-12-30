"""An archived batch cannot be deleted out from under its archive.

Hand expectation first: the January batch holds 1 task, excluded
with a reason, so it is finished (final 0, excluded 1, unfinished
0) and the lead archives it at month closing. Deleting it while
archived -- even typing its name exactly, as reversing an import
asks -- must be refused naming the archive, and the batch with
its 1 task must still be there: an archived batch is read-only,
so a closed month cannot be erased in a cleanup. The way back
stays on screen: restore the batch with actor and reason, and
only then does the same delete reverse the import -- including
its exclusion record, which the delete used to leave behind, so
reversing a batch with an excluded task crashed on the foreign
key instead of reversing anything.
"""

import unittest

from labelward.import_csv import parse_csv
from labelward.store import Store
from labelward.store_common import StoreError

LABELS = ["positive", "negative"]


class ArchivedBatchDeleteTest(unittest.TestCase):
    def test_archived_batch_delete_refused_until_restored(self) -> None:
        store = Store(":memory:")
        result = parse_csv("id,text\nt-1,one\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = store.create_batch_from_import(
            "january-closed", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        item_id = store.list_items(batch_id)[0]["id"]
        store.exclude_item(item_id, "duplicate of t-0", "QA lead")
        state = store.archive_batch(batch_id, "QA lead", "month closed")
        self.assertTrue(state["archived"])
        self.assertEqual(
            (state["tasks"], state["excluded"], state["unfinished"]), (1, 1, 0)
        )

        with self.assertRaises(StoreError) as caught:
            store.delete_batch(batch_id, "january-closed")
        self.assertIn("archived", str(caught.exception))
        batch = store.get_batch(batch_id)
        assert batch is not None
        self.assertEqual(len(store.list_items(batch_id)), 1)

        store.restore_batch(batch_id, "QA lead", "wrong file after all")
        store.delete_batch(batch_id, "january-closed")
        self.assertIsNone(store.get_batch(batch_id))
        store.close()


if __name__ == "__main__":
    unittest.main()
