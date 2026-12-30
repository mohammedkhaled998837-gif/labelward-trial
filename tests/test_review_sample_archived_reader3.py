"""Review-sample writes refuse an archived (read-only) batch.

Hand expectation: two agreed finals, one active sample of both with
one correct verdict, and one cancelled sample. After archiving,
drawing, recording or clearing a verdict, cancelling the active
sample, and restoring the cancelled sample must all refuse naming
the archive. The samples stay exactly active reviewed 1 errors 0
and cancelled reviewed 0.
"""

import json
import unittest
from collections.abc import Callable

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


class ReviewSampleArchivedReader3Test(unittest.TestCase):
    def test_review_sample_writes_refuse_archived_batch(self) -> None:
        day = HttpDay()
        self.addCleanup(day.close)
        store = day.store
        status, _, location = day.post_multipart(
            "/import",
            {
                "batch_name": "sample-archived",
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

        active_id = int(
            store.draw_review_sample(batch_id, "2", "7", "95", "QA lead")["id"]
        )
        active = store.get_review_sample(active_id)
        assert active is not None
        first_item = int(active["items"][0]["item_id"])
        second_item = int(active["items"][1]["item_id"])
        store.record_review_verdict(
            batch_id, active_id, first_item, "correct", "QA lead", ""
        )
        cancelled_id = int(
            store.draw_review_sample(batch_id, "1", "8", "95", "QA lead")["id"]
        )
        store.set_review_sample_status(
            batch_id, cancelled_id, "cancelled", "QA lead", "duplicate"
        )
        store.archive_batch(batch_id, "QA lead", "finished and filed")

        writes: tuple[Callable[[], object], ...] = (
            lambda: store.draw_review_sample(batch_id, "1", "9", "95", "QA lead"),
            lambda: store.record_review_verdict(
                batch_id, active_id, second_item, "error", "QA lead", ""
            ),
            lambda: store.clear_review_verdict(
                batch_id, active_id, first_item, "QA lead"
            ),
            lambda: store.set_review_sample_status(
                batch_id, active_id, "cancelled", "QA lead", "late"
            ),
            lambda: store.set_review_sample_status(
                batch_id, cancelled_id, "active", "QA lead", ""
            ),
        )
        for write in writes:
            with self.assertRaises(StoreError) as caught:
                write()
            self.assertIn("archived", str(caught.exception))

        samples = store.list_review_samples(batch_id)
        self.assertEqual(
            [
                (row["id"], row["status"], row["reviewed"], row["errors"])
                for row in samples
            ],
            [(active_id, "active", 1, 0), (cancelled_id, "cancelled", 0, 0)],
        )


if __name__ == "__main__":
    unittest.main()
