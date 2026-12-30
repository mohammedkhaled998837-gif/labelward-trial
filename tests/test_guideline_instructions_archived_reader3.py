"""Guideline and instruction writes refuse an archived batch.

Hand expectation: one task excluded, guideline v1 recorded and
acknowledged by Sara, instruction set A version 1 attached, then
the batch archived (read-only). Adding guideline v2, correcting
v1, withdrawing v1, adding an acknowledgement, attaching set B,
and detaching set A must each refuse naming the archive, and the
standing state stays exactly: guideline versions [v1 standing]
with acks [Sara], attached instruction set A version 1 -- the
same refusal gold, feedback, and the other batch writes give.
"""

import unittest
from collections.abc import Callable

from labelward.import_csv import parse_csv
from labelward.store_common import StoreError
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class GuidelineInstructionsArchivedReader3Test(unittest.TestCase):
    def test_writes_refuse_archived_batch(self) -> None:
        day = HttpDay()
        self.addCleanup(day.close)
        store = day.store
        result = parse_csv("id,text\nt-1,one\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = store.create_batch_from_import(
            "guideline-archived", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        labeler_ids = []
        for name in ("Sara", "Omar"):
            labeler, _ = store.add_labeler(name)
            labeler_ids.append(labeler["id"])
        store.assign_batch(batch_id, labeler_ids, 0)
        v1 = store.add_guideline_version(
            batch_id, "v1", "2026-12-01", "First rules", "QA lead"
        )
        store.add_guideline_ack(
            batch_id, v1, "Sara", "acknowledged", "QA lead", ack_date="2026-12-01"
        )
        set_a = store.create_instruction_set(
            "Set A", LABELS, "Label the sentiment.", "QA lead"
        )
        store.attach_instructions(batch_id, set_a["versions"][0]["id"], "QA lead")
        set_b = store.create_instruction_set(
            "Set B", LABELS, "Label it the other way.", "QA lead"
        )
        for item in store.list_items(batch_id):
            store.exclude_item(item["id"], "client withdrew", "QA lead")
        store.archive_batch(batch_id, "QA lead", "finished and filed")

        writes: list[Callable[[], object]] = [
            lambda: store.add_guideline_version(
                batch_id, "v2", "2026-12-02", "Second rules", "QA lead"
            ),
            lambda: store.correct_guideline_version(
                batch_id, v1, "v1x", "2026-12-01", "First rules", "typo", "QA lead"
            ),
            lambda: store.withdraw_guideline_version(batch_id, v1, "wrong", "QA lead"),
            lambda: store.add_guideline_ack(
                batch_id, v1, "Omar", "acknowledged", "QA lead"
            ),
            lambda: store.attach_instructions(
                batch_id, set_b["versions"][0]["id"], "QA lead", "wrong citation"
            ),
            lambda: store.detach_instructions(batch_id, "QA lead", "wrong citation"),
        ]
        for write in writes:
            with self.assertRaises(StoreError) as caught:
                write()
            self.assertIn("archived", str(caught.exception))

        report = store.guideline_version(batch_id)
        self.assertEqual(
            [
                (
                    row["version"],
                    row["withdrawn"],
                    [ack["labeler_name"] for ack in row["acks"]],
                )
                for row in report["versions"]
            ],
            [("v1", False, ["Sara"])],
        )
        batch = store.get_batch(batch_id)
        assert batch is not None
        attached = store.batch_instructions(batch)
        assert attached is not None
        self.assertEqual((attached["set_name"], attached["version_no"]), ("Set A", 1))


if __name__ == "__main__":
    unittest.main()
