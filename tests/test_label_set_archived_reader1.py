"""Label-set edits refuse an archived (read-only) batch.

Hand expectation: one task, Sara and Omar both label it positive,
so it is final and the batch archives. The label set is
positive/negative/neutral. While archived, adding a label,
removing the unused neutral, and renaming positive must all
refuse naming the archive, and the set stays exactly
positive/negative/neutral. After restore with a reason, renaming
positive to pos works and the set is pos/negative/neutral.
"""

import unittest
from collections.abc import Callable

from labelward.import_csv import parse_csv
from labelward.store_common import StoreError
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral"]


class LabelSetArchivedReader1Test(unittest.TestCase):
    def test_label_set_edits_refuse_archived_batch(self) -> None:
        day = HttpDay()
        self.addCleanup(day.close)
        store = day.store
        sara, _ = store.add_labeler("Sara")
        omar, _ = store.add_labeler("Omar")
        result = parse_csv("id,text\nt-1,one\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = store.create_batch_from_import(
            "label-set-archived", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        store.assign_batch(batch_id, [sara["id"], omar["id"]], 1)
        for labeler in (sara, omar):
            for assignment in store.assignments_for_labeler(labeler["id"]):
                store.submit(assignment["id"], [{"label": "positive"}])
        store.archive_batch(batch_id, "QA lead", "finished and filed")

        writes: list[Callable[[], object]] = [
            lambda: store.add_label(batch_id, "mixed", "QA lead"),
            lambda: store.remove_label(batch_id, "neutral", "QA lead"),
            lambda: store.rename_label(batch_id, "positive", "pos", "QA lead"),
        ]
        for write in writes:
            with self.assertRaises(StoreError) as caught:
                write()
            self.assertIn("archived", str(caught.exception))
        batch = store.get_batch(batch_id)
        assert batch is not None
        self.assertEqual(batch["label_set"], LABELS)

        store.restore_batch(batch_id, "QA lead", "client asked for a fix")
        self.assertEqual(
            store.rename_label(batch_id, "positive", "pos", "QA lead"),
            ["pos", "negative", "neutral"],
        )


if __name__ == "__main__":
    unittest.main()
