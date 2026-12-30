"""Printable sample audit sheet, hand-calculated first.

20 tasks with finals, sample size 5, seed 7, 95% confidence declared
by the lead. No verdicts: 0 of 5 reviewed and no error rate (never a
silent 0%). Verdicts 1 error + 4 correct: 5 of 5 reviewed, error
rate 1/5 = 0.2000, Wilson 95% interval [0.0362, 0.6245]. The print
page carries the same numbers as the screen and the CSV, the draw
recipe and the Wilson source, and no editing controls. A cancelled
sample prints as cancelled with its reason; restoring prints active.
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
                "id": f"A{no:02d}",
                "data": {"text": f"audit message {no}"},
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


class SampleAuditPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "audit-batch",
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
            "audit.json",
            agreed_file(20),
        )
        self.assertEqual(status, 303)
        self.assertNotIn("err=", location or "")
        self.batch_id = self.store.list_batches()[0]["id"]

    def tearDown(self) -> None:
        self.day.close()

    def post(self, path: str, fields: Mapping[str, FieldValue]) -> None:
        status, _, location = self.day.post_form(
            path, fields, referer=f"/batch/{self.batch_id}/review-sample"
        )
        self.assertEqual(status, 303, path)
        self.assertNotIn("err=", location or "", path)

    def print_url(self, sample_id: int) -> str:
        return f"/batch/{self.batch_id}/review-sample/{sample_id}/print"

    def test_print_matches_screen_and_csv(self) -> None:
        self.post(
            f"/batch/{self.batch_id}/review-sample",
            {
                "size": "5",
                "seed": "7",
                "confidence": "95",
                "drawn_by": "QA lead",
            },
        )
        sample_id = int(self.store.list_review_samples(self.batch_id)[-1]["id"])
        sample = self.store.get_review_sample(sample_id)
        assert sample is not None
        sampled = [row["external_id"] for row in sample["items"]]

        # The sample screen links to the print page.
        status, screen = self.day.get(f"/batch/{self.batch_id}/review-sample")
        self.assertEqual(status, 200)
        self.assertIn(f'href="{self.print_url(sample_id)}"', screen)

        # No verdicts yet: print says so, never a 0% rate.
        status, page = self.day.get(self.print_url(sample_id))
        self.assertEqual(status, 200)
        self.assertIn("0 of 5 reviewed", page)
        self.assertIn("no error rate yet", page)
        self.assertNotIn("0.0000", page)

        for index, row in enumerate(sample["items"]):
            self.post(
                f"/batch/{self.batch_id}/review-sample/{sample_id}/verdict",
                {
                    "item_id": str(row["item_id"]),
                    "verdict": "error" if index == 0 else "correct",
                    "reviewer": "QA lead",
                    "note": "Wrong tone." if index == 0 else "",
                },
            )

        status, page = self.day.get(self.print_url(sample_id))
        self.assertEqual(status, 200)
        for text in (
            "audit-batch",
            "Size 5 of population 20",
            "seed 7",
            "95%",
            "QA lead",
            "5 of 5 reviewed",
            "1/5 = 0.2000",
            "0.0362",
            "0.6245",
            "Wilson",
            "10.1080/01621459.1927.10502953",
            "SHA-256",
            "Wrong tone.",
            "@media print",
            "no-print",
        ):
            self.assertIn(text, page)
        for external_id in sampled:
            self.assertIn(external_id, page)
        # A printed audit sheet carries no editing controls or nav.
        for control in ("<form", "<input", "<button", "<nav", "<select"):
            self.assertNotIn(control, page)
        self.assertIn(
            f'href="/batch/{self.batch_id}/review-sample/{sample_id}.csv"',
            page,
        )

        # The CSV export agrees with the printed numbers.
        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_id}/review-sample/{sample_id}.csv"
        )
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
        flat = [cell for row in rows for cell in row]
        self.assertIn("0.2000", flat)
        self.assertIn("0.0362", flat)
        self.assertIn("0.6245", flat)

    def test_cancelled_prints_as_cancelled_and_unknown_404(self) -> None:
        self.post(
            f"/batch/{self.batch_id}/review-sample",
            {
                "size": "5",
                "seed": "7",
                "confidence": "95",
                "drawn_by": "QA lead",
            },
        )
        sample_id = int(self.store.list_review_samples(self.batch_id)[-1]["id"])
        self.post(
            f"/batch/{self.batch_id}/review-sample/{sample_id}/cancel",
            {"actor": "QA lead", "reason": "Drawn from the wrong batch."},
        )
        status, page = self.day.get(self.print_url(sample_id))
        self.assertEqual(status, 200)
        self.assertIn("cancelled", page)
        self.assertIn("Drawn from the wrong batch.", page)

        self.post(
            f"/batch/{self.batch_id}/review-sample/{sample_id}/restore",
            {"actor": "QA lead"},
        )
        status, page = self.day.get(self.print_url(sample_id))
        self.assertEqual(status, 200)
        self.assertIn("active", page)
        self.assertNotIn("Drawn from the wrong batch.", page)

        status, _ = self.day.get(self.print_url(999999))
        self.assertEqual(status, 404)
        status, _ = self.day.get(f"/batch/999999/review-sample/{sample_id}/print")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
