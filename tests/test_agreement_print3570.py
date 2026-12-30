"""Printable agreement sheet (sheet 3570).

Hand-calculated first: Sara vs Omar on 4 double-labeled tasks.
G1 both positive, G2 both negative, =G3 Sara positive/Omar negative,
<G4> Sara negative/Omar positive. Raw agreement 2/4 = 0.5000.
Marginals 2/2 each, expected 0.5, kappa 0.0000. Alpha nominal:
observed disagreement 0.5, expected 32/56, alpha 0.1250.
=G3 adjudicated positive; <G4> not adjudicated yet.
"""

import csv
import io
import json
import unittest
from collections.abc import Mapping

from tests.http_helper import FieldValue, HttpDay

ANSWERS = {
    "G1": ((21, "positive"), (22, "positive")),
    "G2": ((21, "negative"), (22, "negative")),
    "=G3": ((21, "positive"), (22, "negative")),
    "<G4>": ((21, "negative"), (22, "positive")),
}


def agreement_file() -> bytes:
    tasks = []
    for no, (ext, answers) in enumerate(ANSWERS.items(), start=1):
        tasks.append(
            {
                "id": ext,
                "data": {"text": f"message {ext}"},
                "annotations": [
                    {
                        "id": no * 100 + who,
                        "result": [
                            {
                                "id": f"r{no}-{who}",
                                "from_name": "sentiment",
                                "to_name": "text",
                                "type": "choices",
                                "value": {"choices": [label]},
                            }
                        ],
                        "was_cancelled": False,
                        "completed_by": who,
                    }
                    for who, label in answers
                ],
                "predictions": [],
            }
        )
    return json.dumps(tasks).encode()


class AgreementPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "agreement-print-batch",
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
            "agreement.json",
            agreement_file(),
        )
        self.assertEqual(status, 303, location)
        self.assertNotIn("err=", location or "")
        self.batch_id = self.store.list_batches()[0]["id"]
        self.items = {
            item["external_id"]: item for item in self.store.list_items(self.batch_id)
        }
        self.post(
            f"/item/{self.items['=G3']['id']}/adjudicate",
            {
                "final_label": "positive",
                "reason": "Clear case.",
                "adjudicator": "QA lead",
            },
        )

    def tearDown(self) -> None:
        self.day.close()

    def post(self, path: str, fields: Mapping[str, FieldValue]) -> None:
        status, _, location = self.day.post_form(path, fields, referer=path)
        self.assertEqual(status, 303, location)
        self.assertNotIn("err=", location or "", location)

    def test_print_sheet_same_numbers_and_csv(self) -> None:
        day, batch_id = self.day, self.batch_id
        status, page = day.get(f"/batch/{batch_id}/disagreements")
        self.assertEqual(status, 200)
        self.assertIn("2/4 = 0.5000", page)
        self.assertIn(f"/batch/{batch_id}/disagreements/print", page)
        self.assertIn(f"/batch/{batch_id}/disagreements.csv", page)

        status, sheet = day.get(f"/batch/{batch_id}/disagreements/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable agreement", sheet)
        self.assertIn("2/4 = 0.5000", sheet)
        self.assertIn("0.0000", sheet)
        self.assertIn("0.1250", sheet)
        self.assertIn("Sara: positive", sheet)
        self.assertIn("Omar: negative", sheet)
        self.assertIn("adjudicated: positive", sheet)
        self.assertIn("not adjudicated yet", sheet)
        self.assertIn("&lt;G4&gt;", sheet)
        self.assertNotIn("<G4>", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by", sheet)
        self.assertIn("Reviewed by", sheet)

        status, raw, _ = day.request("GET", f"/batch/{batch_id}/disagreements.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual([row["external_id"] for row in rows], ["'=G3", "<G4>"])
        self.assertEqual({row["raw_agreed"] for row in rows}, {"2"})
        self.assertEqual({row["raw_compared"] for row in rows}, {"4"})
        self.assertEqual({row["raw_agreement"] for row in rows}, {"0.5000"})
        self.assertEqual({row["alpha"] for row in rows}, {"0.1250"})
        self.assertIn("adjudicated: positive", rows[0]["adjudication"])
        self.assertEqual(rows[1]["adjudication"], "not adjudicated yet")

        status, _ = day.get("/batch/999999/disagreements/print")
        self.assertEqual(status, 404)
        status, _, _ = day.request("GET", "/batch/999999/disagreements.csv")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
