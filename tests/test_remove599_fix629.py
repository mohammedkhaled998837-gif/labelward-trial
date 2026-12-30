"""Removing a pending assignment whose label was withdrawn.

Submit, then withdraw: the assignment is pending again but the
withdrawn submission row (and its history) stays on record. Removing
that assignment used to delete the assignment row straight into the
submissions foreign key, raising an uncaught IntegrityError that
dropped the HTTP connection with no response. The removal must be
refused by name -- the withdrawn answer is history and is not deleted
quietly -- and nothing changes. A pending assignment with no
submission still removes as before.
"""

from __future__ import annotations

import unittest
import urllib.parse
from typing import TYPE_CHECKING

from labelward.importers import parse_csv
from labelward.store import Store, StoreError
from tests.http_helper import HttpDay

if TYPE_CHECKING:
    from labelward.store_batches_assign import LabelerQueueRow
    from labelward.store_batches_labelers import LabelerRow
    from labelward.store_common import Annotation

LABELS = ["cedar629", "fern629"]


def ann(label: str) -> list[Annotation]:
    return [{"label": label, "bbox": None, "coord": None}]


def make_assigned(
    store: Store,
) -> tuple[int, LabelerRow, list[LabelerQueueRow]]:
    """2 tasks, one labeler, both assignments pending."""
    result = parse_csv("id,text\n62901,task one\n62902,task two\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        "remove629", "classification", LABELS, "csv", result
    )
    if not isinstance(batch_id, int):
        raise AssertionError("clean import created no batch")
    mona, _ = store.add_labeler("Mona629")
    store.assign_batch(batch_id, [mona["id"]], 0)
    pending = sorted(
        store.assignments_for_labeler(mona["id"]), key=lambda a: a["external_id"]
    )
    return batch_id, mona, pending


class RemoveWithdrawnAssignment629Test(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)
        self.batch, self.mona, self.pending = make_assigned(self.store)

    def withdrawn_assignment(self) -> LabelerQueueRow:
        target = self.pending[0]
        # Two submissions: the first answer is archived in history.
        self.store.submit(target["id"], ann("cedar629"))
        self.store.submit(target["id"], ann("fern629"))
        self.assertTrue(self.store.withdraw_label(target["id"], "Mona629"))
        after = self.store.get_assignment(target["id"])
        self.assertEqual(after["status"], "pending")
        self.assertEqual(after["submission"]["status"], "withdrawn")
        return target

    def test_remove_withdrawn_refused_named_nothing_changes(self) -> None:
        target = self.withdrawn_assignment()
        with self.assertRaises(StoreError) as caught:
            self.store.remove_assignment(target["id"])
        message = str(caught.exception)
        self.assertIn("62901", message)
        self.assertIn("withdrawn", message)
        self.assertIn("nothing was removed", message)
        after = self.store.get_assignment(target["id"])
        self.assertIsNotNone(after)
        self.assertEqual(after["status"], "pending")
        self.assertEqual(after["submission"]["status"], "withdrawn")
        self.assertEqual(after["submission"]["label"], "fern629")
        history = self.store.db.execute(
            "SELECT COUNT(*) AS n FROM submission_history"
        ).fetchone()
        self.assertEqual(history["n"], 1)

    def test_remove_plain_pending_still_works(self) -> None:
        plain = self.pending[1]
        self.store.remove_assignment(plain["id"])
        self.assertIsNone(self.store.get_assignment(plain["id"]))

    def test_remove_withdrawn_over_http_refused_not_disconnect(self) -> None:
        day = HttpDay()
        self.addCleanup(day.close)
        _, _, pending = make_assigned(day.store)
        target = pending[0]
        day.store.submit(target["id"], ann("cedar629"))
        self.assertTrue(day.store.withdraw_label(target["id"], "Mona629"))
        # A named refusal redirects back with the error shown, like
        # every other StoreError; it must not drop the connection.
        status, _, location = day.post_form(f"/assignment/{target['id']}/remove", {})
        self.assertEqual(status, 303)
        shown = urllib.parse.unquote(location or "")
        self.assertIn("err=", shown)
        self.assertIn("62901", shown)
        self.assertIn("withdrawn", shown)
        self.assertIn("nothing was removed", shown)
        after = day.store.get_assignment(target["id"])
        self.assertIsNotNone(after)
        self.assertEqual(after["submission"]["status"], "withdrawn")


if __name__ == "__main__":
    unittest.main()
