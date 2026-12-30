"""Overlap cannot shrink below existing double-labeled tasks, and
recorded dates are strict YYYY-MM-DD (breaker757 defects)."""

import unittest

from labelward.importers import parse_csv
from labelward.store import Store, StoreError

LABELS = ["positive", "negative"]


def make_batch(store: Store, name: str, recorded_date: str | None = None) -> int:
    rows = "\n".join(f"7650{i},task {i}" for i in range(1, 5))
    result = parse_csv("id,text\n" + rows + "\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result, recorded_date=recorded_date
    )
    if not isinstance(batch_id, int):
        raise AssertionError(f"import of {name!r} created no batch")
    return batch_id


class OverlapShrinkTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.ana, _ = self.store.add_labeler("Ana765")
        self.ben, _ = self.store.add_labeler("Ben765")
        self.batch_id = make_batch(self.store, "overlap765")

    def assignment_count(self) -> int:
        return int(
            self.store.db.execute(
                "SELECT COUNT(*) AS n FROM assignments WHERE batch_id = ?",
                (self.batch_id,),
            ).fetchone()["n"]
        )

    def test_shrink_below_existing_double_refused_named_nothing_changed(self) -> None:
        outcome = self.store.assign_batch(
            self.batch_id, [self.ana["id"], self.ben["id"]], 2
        )
        self.assertEqual(len(outcome["overlap_items"]), 2)
        # Both labelers submit on the double-labeled tasks.
        for labeler in (self.ana, self.ben):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                if assignment["external_id"] in outcome["overlap_items"]:
                    self.store.submit(
                        assignment["id"],
                        [{"label": "positive", "bbox": None, "coord": None}],
                    )
        before = self.assignment_count()
        for chosen in (0, 1):
            with self.assertRaises(StoreError) as caught:
                self.store.assign_batch(
                    self.batch_id, [self.ana["id"], self.ben["id"]], chosen
                )
            message = str(caught.exception)
            self.assertIn("2 task(s) already double-labeled", message)
            for external_id in outcome["overlap_items"]:
                self.assertIn(external_id, message)
            self.assertIn("nothing was assigned", message)
            self.assertEqual(self.store.get_batch(self.batch_id)["overlap_count"], 2)
            self.assertEqual(self.assignment_count(), before)
        # Re-choosing the same overlap, or a larger one, still works.
        same = self.store.assign_batch(
            self.batch_id, [self.ana["id"], self.ben["id"]], 2
        )
        self.assertEqual(same["created"], 0)
        larger = self.store.assign_batch(
            self.batch_id, [self.ana["id"], self.ben["id"]], 3
        )
        self.assertEqual(larger["created"], 1)
        self.assertEqual(self.store.get_batch(self.batch_id)["overlap_count"], 3)

    def test_pending_double_assignments_also_block_shrink(self) -> None:
        self.store.assign_batch(self.batch_id, [self.ana["id"], self.ben["id"]], 2)
        with self.assertRaises(StoreError) as caught:
            self.store.assign_batch(self.batch_id, [self.ana["id"], self.ben["id"]], 0)
        self.assertIn("already double-labeled", str(caught.exception))
        self.assertEqual(self.store.get_batch(self.batch_id)["overlap_count"], 2)


class RecordedDateStrictTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")

    def test_basic_and_week_forms_refused_nothing_saved(self) -> None:
        for written in ("20440719", "2044-W29-4", "2044-7-19", "19-07-2044"):
            with self.assertRaises(StoreError) as caught:
                make_batch(self.store, f"bad-{written}", recorded_date=written)
            self.assertIn("YYYY-MM-DD", str(caught.exception))
            self.assertIn(written, str(caught.exception))
        self.assertEqual(self.store.list_batches(), [])
        with self.assertRaises(StoreError):
            self.store.add_labeler("Cid765", joined_date="20440719")
        self.assertEqual(self.store.list_labelers(), [])

    def test_real_yyyy_mm_dd_still_works_and_blank_is_none(self) -> None:
        batch_id = make_batch(self.store, "good765", recorded_date="2044-07-19")
        self.assertEqual(self.store.get_batch(batch_id)["recorded_date"], "2044-07-19")
        blank_id = make_batch(self.store, "blank765")
        # Blank means today, the entry date, as the screen says.
        self.assertRegex(
            self.store.get_batch(blank_id)["recorded_date"],
            r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
        )


if __name__ == "__main__":
    unittest.main()
