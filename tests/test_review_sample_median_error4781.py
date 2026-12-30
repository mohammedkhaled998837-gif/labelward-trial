"""Median error rate across active reviewed review samples.

Hand-calculated first: active reviewed samples have error rates
1/5 = 0.2000, 2/4 = 0.5000, and 0/2 = 0.0000, so the median
(middle value after sorting 0.0000, 0.2000, 0.5000) is 0.2000.
Adding an active 3/4 = 0.7500 sample gives the even-count median
(0.2000 + 0.5000) / 2 = 0.3500. An unreviewed active sample and a
cancelled 1/1 = 1.0000 sample stay outside the median. With no
active reviewed sample the median is undefined, never zero.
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
                "id": f"M{no:02d}",
                "data": {"text": f"median sample message {no}"},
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


class ReviewSampleMedianErrorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "median-error4781",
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
        return [row["median_error_rate"] for row in rows]

    def test_median_active_reviewed_samples_screen_print_csv(self) -> None:
        day, batch_id = self.day, self.batch_id

        # Nothing drawn yet: undefined on screen and print.
        _, page = day.get(f"/batch/{batch_id}/review-sample")
        self.assertIn("Median error rate across active reviewed samples", page)
        self.assertIn("undefined", page)
        _, sheet = day.get(f"/batch/{batch_id}/review-sample/print")
        self.assertIn("Median error rate across active reviewed samples", sheet)
        self.assertIn("undefined", sheet)

        sample_a = self.draw(5, 7)
        self.verdicts(sample_a, ["error", "correct", "correct", "correct", "correct"])
        sample_b = self.draw(4, 3)
        self.verdicts(sample_b, ["error", "error", "correct", "correct"])
        sample_c = self.draw(2, 9)
        self.verdicts(sample_c, ["correct", "correct"])
        self.draw(3, 11)  # active but unreviewed: outside the median
        cancelled = self.draw(1, 13)
        self.verdicts(cancelled, ["error"])
        self.store.set_review_sample_status(
            batch_id, cancelled, "cancelled", "QA lead", "drawn twice"
        )

        _, page = day.get(f"/batch/{batch_id}/review-sample")
        self.assertIn("Median error rate across active reviewed samples: 0.2000", page)
        _, sheet = day.get(f"/batch/{batch_id}/review-sample/print")
        self.assertIn("Median error rate across active reviewed samples: 0.2000", sheet)
        self.assertEqual(self.median_cells(), ["0.2000"] * 5)

        sample_d = self.draw(4, 17)
        self.verdicts(sample_d, ["error", "error", "error", "correct"])
        _, page = day.get(f"/batch/{batch_id}/review-sample")
        self.assertIn("Median error rate across active reviewed samples: 0.3500", page)
        _, sheet = day.get(f"/batch/{batch_id}/review-sample/print")
        self.assertIn("Median error rate across active reviewed samples: 0.3500", sheet)
        self.assertEqual(self.median_cells(), ["0.3500"] * 6)


if __name__ == "__main__":
    unittest.main()
