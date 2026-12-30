"""Typed overlap count spellings (user day step 2).

Worked example: the unannotated fixture batch has 3 tasks. With two
labelers and overlap 1, assignment creates 3 primary + 1 overlap = 4
assignments. A typed spelling that is not a plain whole number
(``+1``, ``1_0`` read as 10, control characters around the digit)
must refuse by name and create nothing, never assign silently.
Arabic-Indic digits and tab/space padding are the same number typed
plainly and assign; the explicit 0 choice assigns 3 primary only.
"""

import hashlib
import pathlib
import unittest

from labelward.importers import parse_label_studio
from labelward.store import Store, StoreError

FIXTURES = pathlib.Path(__file__).resolve().parent.parent / "fixtures"
LABELS = ["positive", "negative", "neutral"]


class OverlapTypedTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        content = (FIXTURES / "edge" / "unannotated-batch.json").read_text(
            encoding="utf-8"
        )
        result = parse_label_studio(
            content, LABELS, annotator_map={}, label_from_name="sentiment"
        )
        batch_id, _ = self.store.create_batch_from_import(
            "overlap typed",
            "classification",
            LABELS,
            "label_studio",
            result,
            content_hash=hashlib.sha256(content.encode()).hexdigest(),
        )
        if batch_id is None:
            raise AssertionError("import created no batch")
        self.batch_id = batch_id
        sara, _ = self.store.add_labeler("سارة (Sara)")
        omar, _ = self.store.add_labeler("عمر (Omar)")
        self.labeler_ids = [sara["id"], omar["id"]]

    def tearDown(self) -> None:
        self.store.close()

    def assignment_count(self) -> int:
        return sum(
            len(self.store.assignments_for_labeler(labeler_id))
            for labeler_id in self.labeler_ids
        )

    def test_poisoned_spellings_refused_named_nothing_assigned(self) -> None:
        for typed, named in [
            ("+1", "+1"),
            ("1_0", "1_0"),
            ("\x0b1", "U+000B"),
            ("1\x85", "U+0085"),
            ("\x0c1", "U+000C"),
        ]:
            with self.subTest(typed=repr(typed)):
                with self.assertRaises(StoreError) as caught:
                    self.store.assign_batch(self.batch_id, self.labeler_ids, typed)
                self.assertIn(named, str(caught.exception))
                self.assertEqual(self.assignment_count(), 0)

    def test_plain_spellings_assign_hand_counts(self) -> None:
        outcome = self.store.assign_batch(self.batch_id, self.labeler_ids, "١")
        self.assertEqual(outcome["overlap_count"], 1)
        self.assertEqual(outcome["created"], 4)
        self.assertEqual(self.assignment_count(), 4)

    def test_tab_padded_and_zero_choice_assign(self) -> None:
        outcome = self.store.assign_batch(self.batch_id, self.labeler_ids, " 0\t")
        self.assertEqual(outcome["overlap_count"], 0)
        self.assertEqual(outcome["created"], 3)
        self.assertEqual(self.assignment_count(), 3)


if __name__ == "__main__":
    unittest.main()
