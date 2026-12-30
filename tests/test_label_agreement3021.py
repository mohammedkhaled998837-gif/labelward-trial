"""Per-label agreement breakdown, hand-calculated first.

Tasks (labels positive/negative/neutral/spam):
T1 pos pos pos; T2 pos pos neg; T3 neg neg; T4 pos neg neutral;
T5 pos alone. Included 4, fewer-than-two 1, pairs 10, same-label
pairs 5, overall 0.5000. positive: 6 assignments, 4 both, 4 mixed,
rate 0.5000. negative: 4, 1, 4, rate 0.2000. neutral: 1, 0, 2,
rate 0.0000 (a real zero). spam unused: rate undefined, never 0.
"""

import csv
import io
import json
import unittest

from labelward.importers import parse_csv
from labelward.store_common import StoreError
from tests.http_helper import HttpDay

TASKS = [
    ("T1", [(11, "positive"), (12, "positive"), (13, "positive")]),
    ("T2", [(11, "positive"), (12, "positive"), (13, "negative")]),
    ("T3", [(11, "negative"), (12, "negative")]),
    ("T4", [(11, "positive"), (12, "negative"), (13, "neutral")]),
    ("T5", [(11, "positive")]),
]


def batch_file() -> bytes:
    records = []
    for no, (task_id, answers) in enumerate(TASKS, start=1):
        records.append(
            {
                "id": task_id,
                "data": {"text": f"message {no}"},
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
    return json.dumps(records).encode()


class LabelAgreementTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def import_batch(self) -> int:
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "label-agreement-batch",
                "format": "label_studio",
                "task_type": "classification",
                "label_set": "positive\nnegative\nneutral\nspam",
                "encoding": "utf-8",
                "text_field": "text",
                "image_field": "image",
                "label_from_name": "sentiment",
                "date_field": "",
                "annotator_map": "11=Amina\n12=Bilal\n13=Carmen",
                "date_order": "unambiguous",
            },
            "batch_file",
            "labels.json",
            batch_file(),
        )
        self.assertEqual(status, 303, location)
        self.assertNotIn("err=", location or "")
        return int(
            next(
                b["id"]
                for b in self.store.list_batches()
                if b["name"] == "label-agreement-batch"
            )
        )

    def test_hand_calculated_breakdown_screen_and_csv(self) -> None:
        batch_id = self.import_batch()
        report = self.store.label_agreement(batch_id)
        self.assertEqual(report["included_tasks"], 4)
        self.assertEqual(report["fewer_than_two"], 1)
        self.assertEqual(report["excluded_tasks"], 0)
        self.assertEqual(report["pairs"], 10)
        self.assertEqual(report["same_pairs"], 5)
        self.assertEqual(report["overall_rate"], 0.5)
        rows = {row["label"]: row for row in report["per_label"]}
        self.assertEqual(rows["positive"]["assignments"], 6)
        self.assertEqual(rows["positive"]["both_pairs"], 4)
        self.assertEqual(rows["positive"]["mixed_pairs"], 4)
        self.assertEqual(rows["positive"]["rate"], 0.5)
        self.assertEqual(rows["negative"]["assignments"], 4)
        self.assertEqual(rows["negative"]["both_pairs"], 1)
        self.assertEqual(rows["negative"]["mixed_pairs"], 4)
        self.assertEqual(rows["negative"]["rate"], 0.2)
        self.assertEqual(rows["neutral"]["rate"], 0.0)
        self.assertEqual(rows["spam"]["assignments"], 0)
        self.assertIsNone(rows["spam"]["rate"])

        status, page = self.day.get(f"/batch/{batch_id}/label-agreement")
        self.assertEqual(status, 200)
        for text in ("0.5000", "0.2000", "0.0000", "undefined", "spam"):
            self.assertIn(text, page)
        status, page = self.day.get(f"/batch/{batch_id}/disagreements")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{batch_id}/label-agreement", page)

        status, raw, _ = self.day.request(
            "GET", f"/batch/{batch_id}/label-agreement.csv"
        )
        self.assertEqual(status, 200)
        csv_rows = {r["label"]: r for r in csv.DictReader(io.StringIO(raw.decode()))}
        self.assertEqual(csv_rows["positive"]["rate"], "0.5000")
        self.assertEqual(csv_rows["negative"]["mixed_pairs"], "4")
        self.assertEqual(csv_rows["spam"]["rate"], "undefined")

    def test_detection_batch_refused_by_name(self) -> None:
        result = parse_csv("id,text\nD1,one\n", ["positive", "negative"])
        batch_id, _ = self.store.create_batch_from_import(
            "boxes", "detection", ["positive", "negative"], "csv", result
        )
        assert isinstance(batch_id, int)
        with self.assertRaises(StoreError) as ctx:
            self.store.label_agreement(batch_id)
        self.assertIn("detection", str(ctx.exception))
        status, raw, _ = self.day.request(
            "GET", f"/batch/{batch_id}/label-agreement.csv"
        )
        self.assertEqual(status, 400)
        self.assertIn("detection", raw.decode())


if __name__ == "__main__":
    unittest.main()
