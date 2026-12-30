"""A recorded sample verdict's form carries reviewer and note.

Hand expectation: Sara reviews a sampled task as an error with
the note "final flipped". Correcting that verdict the next day
must not force retyping who reviewed it and why from memory:
recording a verdict overwrites reviewer and note with what is
submitted, so a blank note silently erases "final flipped" and
a mistyped reviewer rewrites who judged it. The verdict form
for that task therefore carries Sara and "final flipped"; the
form for a task with no verdict yet stays blank, and neither
verdict choice is preselected.
"""

import json
import re
import unittest

from tests.http_helper import HttpDay


def agreed_file() -> bytes:
    tasks = []
    for no in (1, 2):
        tasks.append(
            {
                "id": f"S{no:02d}",
                "data": {"text": f"sample message {no}"},
                "annotations": [
                    {
                        "id": no * 10 + who,
                        "result": [
                            {
                                "id": f"r{no}-{who}",
                                "from_name": "sentiment",
                                "to_name": "text",
                                "type": "choices",
                                "value": {"choices": ["positive"]},
                            }
                        ],
                        "was_cancelled": False,
                        "completed_by": who,
                    }
                    for who in (11, 12)
                ],
                "predictions": [],
            }
        )
    return json.dumps(tasks).encode()


class ReviewSampleVerdictFormReader1Test(unittest.TestCase):
    def test_verdict_form_carries_reviewer_and_note(self) -> None:
        day = HttpDay()
        try:
            status, _, location = day.post_multipart(
                "/import",
                {
                    "batch_name": "verdict-form-batch",
                    "format": "label_studio",
                    "task_type": "classification",
                    "label_set": "positive\nnegative",
                    "encoding": "utf-8",
                    "text_field": "text",
                    "image_field": "image",
                    "label_from_name": "sentiment",
                    "date_field": "",
                    "annotator_map": "11=Lina\n12=Yara",
                    "date_order": "unambiguous",
                },
                "batch_file",
                "sample.json",
                agreed_file(),
            )
            self.assertEqual(status, 303)
            self.assertNotIn("err=", location or "")
            batch_id = day.store.list_batches()[0]["id"]
            sample = day.store.draw_review_sample(batch_id, "2", "7", "95", "QA lead")
            detail = day.store.get_review_sample(sample["id"])
            assert detail is not None
            item_id = detail["items"][0]["item_id"]
            day.store.record_review_verdict(
                batch_id, sample["id"], item_id, "error", "Sara", "final flipped"
            )
            status, page = day.get(f"/batch/{batch_id}/review-sample")
            self.assertEqual(status, 200)
            reviewers = re.findall(r'name="reviewer" value="([^"]*)"', page)
            notes = re.findall(r'name="note" value="([^"]*)"', page)
            # The reviewed task carries Sara / final flipped; the
            # unreviewed task's form stays blank.
            self.assertIn("Sara", reviewers)
            self.assertIn("", reviewers)
            self.assertIn("final flipped", notes)
            self.assertIn("", notes)
            self.assertNotIn('value="error" checked', page)
            self.assertNotIn('value="correct" checked', page)
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
