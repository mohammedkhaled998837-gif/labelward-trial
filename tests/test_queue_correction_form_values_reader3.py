"""Queue correction forms carry the recorded text values.

Hand expectation: rework on t-1 assigned to Omar on 2027-01-15,
"redo against the final", done 2027-01-16 by Omar, "redone and
checked". Correcting only the done note must not force retyping
the assignee, both dates, the note, and who finished it from
memory -- a typo silently rewrites the tracked record and moves
the days-to-finish. The correction form therefore carries every
recorded text value; the task and state choices stay
unpreselected and the assign form stays blank.
"""

import re
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def _forms(page: str, action_part: str) -> list[str]:
    return [
        match.group(0)
        for match in re.finditer(
            r'<form method="post" action="[^"]*'
            + re.escape(action_part)
            + r'"[^>]*>.*?</form>',
            page,
            re.S,
        )
    ]


class QueueCorrectionFormValuesTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        store = self.day.store
        result = parse_csv("id,text\nt-1,one\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = store.create_batch_from_import(
            "queue-form-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        sara, _ = store.add_labeler("Sara")
        omar, _ = store.add_labeler("Omar")
        store.assign_batch(batch_id, [sara["id"], omar["id"]], 1)
        item_id = store.list_items(batch_id)[0]["id"]
        for labeler, label in ((sara["id"], "positive"), (omar["id"], "negative")):
            assignment = store.db.execute(
                "SELECT id FROM assignments WHERE item_id = ? AND labeler_id = ?",
                (item_id, labeler),
            ).fetchone()
            store.submit(int(assignment["id"]), [{"label": label}])
        store.adjudicate(item_id, [{"label": "positive"}], "lead decision", "QA lead")
        self.entry_id = store.add_rework_queue_item(
            batch_id,
            item_id,
            "Omar",
            "2027-01-15",
            "redo against the final",
            "done",
            "QA lead",
            done_date="2027-01-16",
            done_by="Omar",
            done_note="redone and checked",
        )

    def tearDown(self) -> None:
        self.day.close()

    def test_correction_form_carries_recorded_values(self) -> None:
        status, page = self.day.get(f"/batch/{self.batch_id}/rework-queue")
        self.assertEqual(status, 200)
        correct = _forms(page, f"/rework-queue/{self.entry_id}/correct")
        self.assertEqual(len(correct), 1)
        for text in (
            'name="assignee" value="Omar"',
            'name="assigned_date" value="2027-01-15"',
            'name="note" value="redo against the final"',
            'name="done_date" value="2027-01-16"',
            'name="done_by" value="Omar"',
            'name="done_note" value="redone and checked"',
        ):
            self.assertIn(text, correct[0])
        self.assertNotIn("selected", correct[0])
        assign = _forms(page, f"/batch/{self.batch_id}/rework-queue")
        self.assertEqual(len(assign), 1)
        self.assertIn('name="assignee" value=""', assign[0])


if __name__ == "__main__":
    unittest.main()
