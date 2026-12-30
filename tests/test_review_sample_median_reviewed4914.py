"""Median reviewed tasks per active reviewed review sample.

Worked out first: active reviewed samples have 5, 4, and 2
reviewed tasks, so the median (middle value after sorting 2, 4,
5) is 4.00. Adding an active sample with 3 reviewed tasks gives
the even-count median (3 + 4) / 2 = 3.50. An unreviewed active
sample and a cancelled sample with 1 reviewed task stay outside.
With no active reviewed sample the median is undefined, never
zero.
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
                "id": f"R{no:02d}",
                "data": {"text": f"median reviewed message {no}"},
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


class ReviewSampleMedianReviewedTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "median-reviewed4914",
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
            "median.json",
            agreed_file(20),
        )
        self.assertEqual(status, 303)
        self.assertNotIn("err=", location or "")
        self.batch_id = int(self.store.list_batches()[0]["id"])

    def tearDown(self) -> None:
        self.day.close()

    def draw(self, size: int, seed: int) -> int:
        row = self.store.draw_review_sample(
            self.batch_id, str(size), str(seed), "95", "QA lead"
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

    def median_cells(self) -> list[str]:
        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_id}/review-sample.csv"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        return [row["median_reviewed_tasks"] for row in rows]

    def test_median_reviewed_tasks_screen_print_csv(self) -> None:
        day, batch_id = self.day, self.batch_id

        # Nothing drawn yet: undefined on screen and print.
        _, page = day.get(f"/batch/{batch_id}/review-sample")
        self.assertIn("Median reviewed tasks per active reviewed sample", page)
        self.assertIn("undefined", page)
        _, sheet = day.get(f"/batch/{batch_id}/review-sample/print")
        self.assertIn("Median reviewed tasks per active reviewed sample", sheet)
        self.assertIn("undefined", sheet)

        sample_a = self.draw(5, 7)
        self.verdicts(sample_a, ["correct"] * 5)
        sample_b = self.draw(4, 3)
        self.verdicts(sample_b, ["correct"] * 4)
        sample_c = self.draw(2, 9)
        self.verdicts(sample_c, ["correct"] * 2)
        self.draw(3, 11)  # active but unreviewed: outside the median
        cancelled = self.draw(1, 13)
        self.verdicts(cancelled, ["error"])
        self.store.set_review_sample_status(
            batch_id, cancelled, "cancelled", "QA lead", "drawn twice"
        )

        _, page = day.get(f"/batch/{batch_id}/review-sample")
        self.assertIn("Median reviewed tasks per active reviewed sample: 4.00", page)
        _, sheet = day.get(f"/batch/{batch_id}/review-sample/print")
        self.assertIn("Median reviewed tasks per active reviewed sample: 4.00", sheet)
        self.assertEqual(self.median_cells(), ["4.00"] * 5)

        sample_d = self.draw(4, 17)
        self.verdicts(sample_d, ["correct"] * 3)
        _, page = day.get(f"/batch/{batch_id}/review-sample")
        self.assertIn("Median reviewed tasks per active reviewed sample: 3.50", page)
        _, sheet = day.get(f"/batch/{batch_id}/review-sample/print")
        self.assertIn("Median reviewed tasks per active reviewed sample: 3.50", sheet)
        self.assertEqual(self.median_cells(), ["3.50"] * 6)


if __name__ == "__main__":
    unittest.main()
