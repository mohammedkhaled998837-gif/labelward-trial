"""The edit-rework-note form carries the recorded note.

Hand expectation: Sara's submitted answer is sent back with the
note "fix tone, keep the greeting". The next day the lead spots
that "tone" should have been "spelling" and opens the task page
to correct the note. Editing overwrites the whole note with what
is submitted, so the form must carry the recorded note to edit
in place; a blank form forces retyping it from memory, and
whatever part is forgotten is silently lost from what Sara is
told to fix.
"""

import re
import unittest

from labelward.importers import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class ReworkNoteFormReader1Test(unittest.TestCase):
    def test_edit_form_carries_recorded_note(self) -> None:
        day = HttpDay()
        try:
            store = day.store
            result = parse_csv("id,text\nt-1,one\n", LABELS)
            self.assertEqual(result["errors"], [])
            batch_id, _ = store.create_batch_from_import(
                "rework-note-form", "classification", LABELS, "csv", result
            )
            sara, _ = store.add_labeler("Sara")
            store.assign_batch(int(batch_id), [sara["id"]], 0)
            assignment = store.assignments_for_labeler(sara["id"])[0]
            store.submit(
                assignment["id"],
                [{"label": "positive", "bbox": None, "coord": None}],
            )
            store.request_rework(
                assignment["id"], "fix tone, keep the greeting", "Lead"
            )
            status, page = day.get(f"/item/{assignment['item_id']}")
            self.assertEqual(status, 200)
            notes = re.findall(r'name="note" value="([^"]*)"', page)
            self.assertEqual(notes, ["fix tone, keep the greeting"])
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
