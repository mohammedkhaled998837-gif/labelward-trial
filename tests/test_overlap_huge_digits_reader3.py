"""Reader 3: overlap count typed with thousands of digits.

Hand expectation: 4 tasks, Sara and Omar. Overlap typed as 5000
zeros then 1 is the number 1, so exactly one task is double-labeled
and 5 assignments are created (4 primary + 1 overlap). Overlap
typed as 5000 nines is far above 4 tasks and must be refused by
name with nothing assigned, not crash the press.
"""

import unittest

from labelward.importers import parse_csv
from labelward.store import Store, StoreError

LABELS = ["positive", "negative"]


def make_batch(store: Store, name: str) -> int:
    result = parse_csv("id,text\nt-1,one\nt-2,two\nt-3,three\nt-4,four\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    return int(batch_id)


class OverlapHugeDigitsReader3Test(unittest.TestCase):
    def test_huge_typed_overlap_read_or_refused_by_name(self) -> None:
        store = Store(":memory:")
        try:
            sara, _ = store.add_labeler("Sara")
            omar, _ = store.add_labeler("Omar")
            batch = make_batch(store, "Huge overlap")
            outcome = store.assign_batch(
                batch, [sara["id"], omar["id"]], "0" * 5000 + "1"
            )
            self.assertEqual(outcome["overlap_count"], 1)
            self.assertEqual(outcome["created"], 5)
            other = make_batch(store, "Huge overlap refused")
            with self.assertRaises(StoreError) as caught:
                store.assign_batch(other, [sara["id"], omar["id"]], "9" * 5000)
            self.assertIn("overlap", str(caught.exception))
            self.assertEqual(store.assignments_for_batch(other), [])
        finally:
            store.close()


if __name__ == "__main__":
    unittest.main()
