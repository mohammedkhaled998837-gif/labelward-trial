"""Reader 3: a labeler with wage money but no assignments.

Hand expectation: Mona has one wage entry, 2 hours at 50 = 100,
and no assignment. Removing her must be refused by name and the
labeler and wage entry must both stay; deleting her would either
crash on the wage foreign key or orphan the money record.
"""

import unittest

from labelward.store import Store, StoreError


class RemoveLabelerWageReader3Test(unittest.TestCase):
    def test_labeler_with_wage_entry_cannot_be_removed(self) -> None:
        store = Store(":memory:")
        try:
            mona, _ = store.add_labeler("Mona")
            statement_id = store.create_wage_statement(
                "2026-12-01",
                "2026-12-31",
                "EGP",
                "2",
                created_by="QA lead",
            )
            store.add_wage_entry(
                statement_id,
                mona["id"],
                "2",
                "50",
                recorded_by="QA lead",
            )
            with self.assertRaises(StoreError) as caught:
                store.remove_labeler(mona["id"])
            self.assertIn("wage", str(caught.exception))
            self.assertIsNotNone(store.get_labeler(mona["id"]))
            count = store.db.execute(
                "SELECT COUNT(*) AS n FROM wage_entries WHERE labeler_id = ?",
                (mona["id"],),
            ).fetchone()["n"]
            self.assertEqual(count, 1)
        finally:
            store.close()
