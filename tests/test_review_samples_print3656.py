"""Printable review samples list for one batch.

Hand-calculated first: 20 tasks with finals. Sample A size 5,
seed 7, 95%: 4 correct + 1 error, reviewed 5, errors 1, rate
1/5 = 0.2000, Wilson [0.0362, 0.6245]. Sample B size 4, seed 3,
90%: no verdicts, reviewed 0, no error rate yet (never 0%).
Sample C size 2, seed 9, 99%: one error verdict, then cancelled
with a reason, named but outside the active totals. List totals:
samples 3, active 2, cancelled 1, reviewed on active samples 5,
errors on active samples 1. The list print and CSV read the same
list_review_samples / get_review_sample rows as the screen.
"""

import csv
import io
import json
import unittest

from tests.http_helper import HttpDay


def agreed_file(count: int) -> bytes:
    tasks = []
    for no in range(1, count + 1):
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


class ReviewSamplesPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "=Samples <b>3656</b>",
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
            "samples.json",
            agreed_file(20),
        )
        self.assertEqual(status, 303)
        self.assertNotIn("err=", location or "")
        self.batch_id = int(self.store.list_batches()[0]["id"])

    def tearDown(self) -> None:
        self.day.close()

    def draw(self, size: int, seed: int, confidence: int) -> int:
        row = self.store.draw_review_sample(
            self.batch_id, str(size), str(seed), str(confidence), "QA lead"
        )
        return int(row["id"])

    def verdicts(self, sample_id: int, verdicts: list[str]) -> None:
        sample = self.store.get_review_sample(sample_id)
        assert sample is not None
        for item, verdict in zip(sample["items"], verdicts, strict=False):
            self.store.record_review_verdict(
                self.batch_id,
                sample_id,
                int(item["item_id"]),
                verdict,
                "QA lead",
                "",
            )

    def test_printable_list_same_rows_as_screen_and_csv(self) -> None:
        day, batch_id = self.day, self.batch_id
        sample_a = self.draw(5, 7, 95)
        self.verdicts(sample_a, ["error", "correct", "correct", "correct", "correct"])
        sample_b = self.draw(4, 3, 90)
        sample_c = self.draw(2, 9, 99)
        self.verdicts(sample_c, ["error"])
        self.store.set_review_sample_status(
            batch_id, sample_c, "cancelled", "QA lead", "drawn <twice>"
        )

        status, page = day.get(f"/batch/{batch_id}/review-sample")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{batch_id}/review-sample/print", page)
        self.assertIn(f"/batch/{batch_id}/review-sample.csv", page)
        self.assertIn("1/5 = 0.2000", page)

        status, sheet = day.get(f"/batch/{batch_id}/review-sample/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable review samples", sheet)
        for text in (
            "Samples 3",
            "Active 2",
            "Cancelled 1",
            "Reviewed on active samples 5",
            "Errors on active samples 1",
            "1/5 = 0.2000",
            "0.0362",
            "0.6245",
            "no error rate yet",
            "cancelled by QA lead: drawn &lt;twice&gt;",
            "=Samples &lt;b&gt;3656&lt;/b&gt;",
            "Prepared by / date",
            "Reviewed by / date",
        ):
            self.assertIn(text, sheet)
        self.assertNotIn("<b>3656</b>", sheet)
        for control in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(control, sheet)
        self.assertIn("@media print", sheet)

        status, raw, _ = day.request("GET", f"/batch/{batch_id}/review-sample.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw.decode())))
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[0][0], "batch")
        by_id = {int(row[1]): row for row in rows[1:]}
        self.assertEqual(by_id[sample_a][0], "'=Samples <b>3656</b>")
        self.assertEqual(by_id[sample_a][2], "active")
        self.assertEqual(by_id[sample_a][9], "0.2000")
        self.assertEqual(by_id[sample_a][10], "0.0362")
        self.assertEqual(by_id[sample_a][11], "0.6245")
        self.assertEqual(by_id[sample_b][7], "0")
        self.assertEqual(by_id[sample_b][9], "")
        self.assertEqual(by_id[sample_c][2], "cancelled")
        self.assertEqual(by_id[sample_c][-3], "drawn <twice>")
        self.assertEqual(rows[0][-2], "median_error_rate")
        self.assertEqual([row[-2] for row in rows[1:]], ["0.2000"] * 3)
        self.assertEqual(rows[0][-1], "median_reviewed_tasks")
        self.assertEqual([row[-1] for row in rows[1:]], ["5.00"] * 3)

    def test_empty_list_named_and_unknown_batch_404(self) -> None:
        day, batch_id = self.day, self.batch_id
        status, sheet = day.get(f"/batch/{batch_id}/review-sample/print")
        self.assertEqual(status, 200)
        self.assertIn("Samples 0", sheet)
        self.assertIn("No review sample drawn yet", sheet)
        status, raw, _ = day.request("GET", f"/batch/{batch_id}/review-sample.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.decode().strip().splitlines()), 1)
        status, _ = day.get("/batch/999999/review-sample/print")
        self.assertEqual(status, 404)
        status, _, _ = day.request("GET", "/batch/999999/review-sample.csv")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
