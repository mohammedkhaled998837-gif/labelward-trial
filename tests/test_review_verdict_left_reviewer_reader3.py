"""A review verdict cannot be recorded in the name of a labeler who left.

Hand expectation: Sara left 2026-12-15 (moved away). A verdict
recorded today in her name is refused naming her and the left date,
and nothing is saved -- the verdict is stamped with today's moment,
so it cannot be work she did before leaving. Omar, still on the
team, records the same verdict normally: reviewed exactly 1,
errors 0.
"""

import json
import unittest

from labelward.store_common import StoreError
from tests.http_helper import HttpDay


def agreed_file() -> bytes:
    tasks = []
    for no in (1, 2):
        tasks.append(
            {
                "id": f"S{no}",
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


class ReviewVerdictLeftReviewerTest(unittest.TestCase):
    def test_verdict_by_left_labeler_refused(self) -> None:
        day = HttpDay()
        self.addCleanup(day.close)
        store = day.store
        status, _, location = day.post_multipart(
            "/import",
            {
                "batch_name": "sample-left-reviewer",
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
        batch_id = int(store.list_batches()[0]["id"])
        sara, _ = store.add_labeler("Sara", joined_date="2026-11-01")
        store.add_labeler("Omar")
        store.mark_labeler_left(
            int(sara["id"]), "moved away", "QA lead", left_date="2026-12-15"
        )
        sample_id = int(
            store.draw_review_sample(batch_id, "2", "7", "95", "QA lead")["id"]
        )
        sample = store.get_review_sample(sample_id)
        assert sample is not None
        item_id = int(sample["items"][0]["item_id"])

        with self.assertRaises(StoreError) as caught:
            store.record_review_verdict(
                batch_id, sample_id, item_id, "correct", "Sara", ""
            )
        self.assertIn("Sara", str(caught.exception))
        self.assertIn("2026-12-15", str(caught.exception))

        store.record_review_verdict(batch_id, sample_id, item_id, "correct", "Omar", "")
        sample = store.get_review_sample(sample_id)
        assert sample is not None
        self.assertEqual(sample["reviewed"], 1)
        self.assertEqual(sample["errors"], 0)


if __name__ == "__main__":
    unittest.main()
