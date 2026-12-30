"""Printable agreement & disagreements sheet (sheet 3567).

Hand-calculated first: 4 double-labeled tasks, Sara/Omar.
T1 pos/pos agree, <T2> pos/neg, T3 neg/pos, T4 neg/neg agree.
Raw agreement 2/4 = 0.5000; margins both 2 pos / 2 neg, pe = 0.5,
kappa = 0.0000; alpha: values 4 pos + 4 neg, Do = 0.5,
De = 1 - 24/56 = 0.5714, alpha = 0.1250. Disagreement list: 2 tasks.
"""

import json
import unittest

from tests.http_helper import HttpDay

ANSWERS = {
    "T1": ("positive", "positive"),
    "<T2>": ("positive", "negative"),
    "T3": ("negative", "positive"),
    "T4": ("negative", "negative"),
}


def batch_file() -> bytes:
    tasks = [
        {
            "id": ext,
            "data": {"text": f"message {ext}"},
            "annotations": [
                {
                    "completed_by": annotator,
                    "result": [
                        {
                            "from_name": "sentiment",
                            "to_name": "text",
                            "type": "choices",
                            "value": {"choices": [label]},
                        }
                    ],
                }
                for annotator, label in zip((21, 22), labels, strict=True)
            ],
            "predictions": [],
        }
        for ext, labels in ANSWERS.items()
    ]
    return json.dumps(tasks).encode()


class DisagreementsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "disagree-print-batch",
                "format": "label_studio",
                "task_type": "classification",
                "label_set": "positive\nnegative",
                "encoding": "utf-8",
                "text_field": "text",
                "image_field": "image",
                "label_from_name": "sentiment",
                "date_field": "",
                "annotator_map": "21=Sara\n22=Omar",
                "date_order": "unambiguous",
            },
            "batch_file",
            "disagree.json",
            batch_file(),
        )
        self.assertEqual(status, 303, location)
        self.assertNotIn("err=", location or "")
        self.batch_id = self.store.list_batches()[0]["id"]

    def tearDown(self) -> None:
        self.day.close()

    def test_print_sheet_same_numbers_and_adjudication(self) -> None:
        day, batch_id = self.day, self.batch_id
        # Screen numbers match the worked example first.
        status, page = day.get(f"/batch/{batch_id}/disagreements")
        self.assertEqual(status, 200)
        self.assertIn("2/4 = 0.5000", page)
        self.assertIn(f"/batch/{batch_id}/disagreements/print", page)

        # Adjudicate <T2> from the screen, then print.
        items = {i["external_id"]: i for i in self.store.list_items(batch_id)}
        status, _, location = day.post_form(
            f"/item/{items['<T2>']['id']}/adjudicate",
            {
                "final_label": "positive",
                "reason": "Sarcasm, still positive.",
                "adjudicator": "QA lead",
            },
            referer=f"/item/{items['<T2>']['id']}",
        )
        self.assertEqual(status, 303, location)
        self.assertNotIn("err=", location or "")
        status, sheet = day.get(f"/batch/{batch_id}/disagreements/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable agreement", sheet)
        self.assertIn("2 disagreement(s)", sheet)
        self.assertIn("2/4 = 0.5000", sheet)
        self.assertIn("0.0000", sheet)  # kappa
        self.assertIn("0.1250", sheet)  # alpha
        self.assertIn("&lt;T2&gt;", sheet)
        self.assertNotIn("<T2>", sheet)
        self.assertIn("Sara: positive", sheet)
        self.assertIn("Omar: negative", sheet)
        self.assertIn("adjudicated: positive", sheet)
        self.assertIn("Sarcasm, still positive.", sheet)
        self.assertIn("not adjudicated yet", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by", sheet)
        self.assertIn("Reviewed by", sheet)

        status, _ = day.get("/batch/999999/disagreements/print")
        self.assertEqual(status, 404)

    def test_archived_batch_prints_named_no_disagreements(self) -> None:
        day = self.day
        status, _, location = day.post_multipart(
            "/import",
            {
                "batch_name": "disagree-empty",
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
            "empty.json",
            json.dumps(
                [
                    {
                        "id": "E1",
                        "data": {"text": "only task here"},
                        "annotations": [
                            {
                                "completed_by": annotator,
                                "result": [
                                    {
                                        "from_name": "sentiment",
                                        "to_name": "text",
                                        "type": "choices",
                                        "value": {"choices": ["positive"]},
                                    }
                                ],
                            }
                            for annotator in (11, 12)
                        ],
                        "predictions": [],
                    }
                ]
            ).encode(),
        )
        self.assertEqual(status, 303, location)
        empty_id = max(b["id"] for b in self.store.list_batches())
        self.store.archive_batch(empty_id, "QA lead", "finished and filed")
        status, sheet = day.get(f"/batch/{empty_id}/disagreements/print")
        self.assertEqual(status, 200)
        self.assertIn("archived", sheet)
        self.assertIn("No disagreements", sheet)
        self.assertIn("1/1 agreed", sheet)
        self.assertNotIn("<form", sheet)


if __name__ == "__main__":
    unittest.main()
