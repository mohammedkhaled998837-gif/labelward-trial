"""Random review sample: declared size and seed, error rate with
its Wilson interval, over HTTP.

Hand-calculated first: 20 tasks, both labelers agree on every one,
so the population of finals is 20. Sample size 5, seed 7, 95%
confidence. Verdicts 4 correct + 1 error: reviewed 5, errors 1,
error rate 1/5 = 0.2000. Wilson score interval, z = 1.959964:
denominator 1 + z^2/5 = 1.7683, centre (0.2 + z^2/10)/1.7683 =
0.3303, half-width z*sqrt(0.2*0.8/5 + z^2/100)/1.7683 = 0.2941,
so [0.0362, 0.6245]. With 0 errors in 5 the rate is 0.0000 and the
interval is [0.0000, 0.4345] -- not a certain zero.
"""

import csv
import io
import json
import unittest
from collections.abc import Mapping

from tests.http_helper import FieldValue, HttpDay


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


class ReviewSampleTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "sample-batch",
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
            agreed_file(20),
        )
        self.assertEqual(status, 303)
        self.assertNotIn("err=", location or "")
        self.batch_id = self.store.list_batches()[0]["id"]

    def tearDown(self) -> None:
        self.day.close()

    def post(
        self, path: str, fields: Mapping[str, FieldValue]
    ) -> tuple[int, str, str | None]:
        return self.day.post_form(
            path, fields, referer=f"/batch/{self.batch_id}/review-sample"
        )

    def draw(self, size: str = "5", seed: str = "7", confidence: str = "95") -> int:
        status, _, location = self.post(
            f"/batch/{self.batch_id}/review-sample",
            {
                "size": size,
                "seed": seed,
                "confidence": confidence,
                "drawn_by": "QA lead",
            },
        )
        self.assertEqual(status, 303, location)
        self.assertNotIn("err=", location or "")
        return int(self.store.list_review_samples(self.batch_id)[-1]["id"])

    def test_sample_verdicts_rate_interval_and_export(self) -> None:
        day, store = self.day, self.store
        # The batch page links to the review sample screen.
        _, batch_page = day.get(f"/batch/{self.batch_id}")
        self.assertIn(f"/batch/{self.batch_id}/review-sample", batch_page)

        sample_id = self.draw()
        sample = store.get_review_sample(sample_id)
        assert sample is not None
        self.assertEqual(sample["population"], 20)
        self.assertEqual(sample["size"], 5)
        self.assertEqual(sample["seed"], 7)
        sampled = [row["external_id"] for row in sample["items"]]
        self.assertEqual(len(set(sampled)), 5)

        # Same size and seed on the same population redraws the
        # same five tasks; the declared seed is the whole recipe.
        again_id = self.draw()
        again = store.get_review_sample(again_id)
        assert again is not None
        self.assertEqual([row["external_id"] for row in again["items"]], sampled)
        status, _, location = self.post(
            f"/batch/{self.batch_id}/review-sample/{again_id}/cancel",
            {"actor": "QA lead", "reason": "Duplicate draw check."},
        )
        self.assertEqual(status, 303)
        self.assertNotIn("err=", location or "")

        # No verdicts yet: no rate is shown, never a silent 0%.
        _, page = day.get(f"/batch/{self.batch_id}/review-sample")
        self.assertIn("0 of 5 reviewed", page)
        self.assertIn("no error rate yet", page)

        items = sample["items"]
        for index, row in enumerate(items):
            status, _, location = self.post(
                f"/batch/{self.batch_id}/review-sample/{sample_id}/verdict",
                {
                    "item_id": str(row["item_id"]),
                    "verdict": "error" if index == 0 else "correct",
                    "reviewer": "QA lead",
                    "note": "Wrong tone." if index == 0 else "",
                },
            )
            self.assertEqual(status, 303, location)
            self.assertNotIn("err=", location or "")

        _, page = day.get(f"/batch/{self.batch_id}/review-sample")
        self.assertIn("5 of 5 reviewed", page)
        self.assertIn("1/5 = 0.2000", page)
        self.assertIn("0.0362", page)
        self.assertIn("0.6245", page)
        self.assertIn("Wilson", page)
        self.assertIn("seed 7", page)

        # Export carries every sampled task and the summary numbers.
        status, raw, _ = day.request(
            "GET", f"/batch/{self.batch_id}/review-sample/{sample_id}.csv"
        )
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw.decode())))
        flat = [cell for row in rows for cell in row]
        for external_id in sampled:
            self.assertIn(external_id, flat)
        self.assertIn("0.2000", flat)
        self.assertIn("7", flat)

        # Changing the one error verdict to correct moves the rate
        # to 0/5 with the Wilson upper bound still named.
        status, _, location = self.post(
            f"/batch/{self.batch_id}/review-sample/{sample_id}/verdict",
            {
                "item_id": str(items[0]["item_id"]),
                "verdict": "correct",
                "reviewer": "QA lead",
                "note": "Re-read: it was right.",
            },
        )
        self.assertEqual(status, 303)
        _, page = day.get(f"/batch/{self.batch_id}/review-sample")
        self.assertIn("0/5 = 0.0000", page)
        self.assertIn("0.4345", page)

        # Clearing a verdict un-reviews that task.
        status, _, location = self.post(
            f"/batch/{self.batch_id}/review-sample/{sample_id}/verdict/clear",
            {"item_id": str(items[0]["item_id"]), "actor": "QA lead"},
        )
        self.assertEqual(status, 303)
        _, page = day.get(f"/batch/{self.batch_id}/review-sample")
        self.assertIn("4 of 5 reviewed", page)

    def test_export_neutralises_formula_cells(self) -> None:
        # A note or name starting with "=" is text the lead wrote,
        # never a spreadsheet formula when the CSV is opened.
        sample_id = self.draw()
        sample = self.store.get_review_sample(sample_id)
        assert sample is not None
        row = sample["items"][0]
        self.store.record_review_verdict(
            self.batch_id,
            sample_id,
            row["item_id"],
            "error",
            "=QA lead",
            "=SUM(A1:A2)",
        )
        csv_text = self.store.review_sample_csv(self.batch_id, sample_id)
        self.assertIn("'=SUM(A1:A2)", csv_text)
        self.assertIn("'=QA lead", csv_text)
        self.assertNotIn(",=SUM", csv_text)
        self.assertNotIn(",=QA", csv_text)

    def test_draw_refusals_name_the_numbers(self) -> None:
        store = self.store
        for fields, named in (
            ({"size": "21", "seed": "7", "confidence": "95"}, "20"),
            ({"size": "0", "seed": "7", "confidence": "95"}, "size"),
            ({"size": "5", "seed": "", "confidence": "95"}, "seed"),
            ({"size": "5", "seed": "7", "confidence": ""}, "confidence"),
            ({"size": "five", "seed": "7", "confidence": "95"}, "size"),
        ):
            status, _, location = self.post(
                f"/batch/{self.batch_id}/review-sample",
                {**fields, "drawn_by": "QA lead"},
            )
            self.assertEqual(status, 303, fields)
            self.assertIn("err=", location or "", fields)
            _, page = self.day.follow(location)
            self.assertIn(named, page, fields)
        self.assertEqual(store.list_review_samples(self.batch_id), [])


if __name__ == "__main__":
    unittest.main()
