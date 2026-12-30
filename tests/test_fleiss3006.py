"""Fleiss' kappa for three or more labelers, hand-calculated first.

Sheet 3006. Three labelers, labels positive/negative:
T1 pos pos pos -> P = 1; T2 pos pos neg -> P = 1/3;
T3 neg neg neg -> P = 1; T4 pos neg neg -> P = 1/3.
Observed agreement = (1 + 1/3 + 1 + 1/3) / 4 = 2/3 = 0.6667.
Assignments: positive 6, negative 6 of 12, shares 0.5 each,
expected agreement = 0.5, kappa = (2/3 - 1/2) / (1/2) = 1/3.
T5 (two answers) and T6 (one answer) never enter; they are
counted as fewer than three. A batch where every included answer
is positive has expected 1 and kappa undefined, never 1. A
two-rater batch includes nothing and kappa is undefined.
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
    ("T3", [(11, "negative"), (12, "negative"), (13, "negative")]),
    ("T4", [(11, "positive"), (12, "negative"), (13, "negative")]),
    ("T5", [(11, "positive"), (12, "negative")]),
    ("T6", [(11, "positive")]),
]


def fleiss_file(tasks: list[tuple[str, list[tuple[int, str]]]]) -> bytes:
    records = []
    for no, (task_id, answers) in enumerate(tasks, start=1):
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


class FleissTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def import_batch(
        self, name: str, tasks: list[tuple[str, list[tuple[int, str]]]]
    ) -> int:
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": name,
                "format": "label_studio",
                "task_type": "classification",
                "label_set": "positive\nnegative",
                "encoding": "utf-8",
                "text_field": "text",
                "image_field": "image",
                "label_from_name": "sentiment",
                "date_field": "",
                "annotator_map": "11=Amina\n12=Bilal\n13=Carmen",
                "date_order": "unambiguous",
            },
            "batch_file",
            "fleiss.json",
            fleiss_file(tasks),
        )
        self.assertEqual(status, 303, location)
        self.assertNotIn("err=", location or "")
        return int(
            next(b["id"] for b in self.store.list_batches() if b["name"] == name)
        )

    def test_hand_calculated_kappa_screen_and_csv(self) -> None:
        batch_id = self.import_batch("fleiss-batch", TASKS)
        report = self.store.fleiss_kappa(batch_id)
        self.assertEqual(report["included_tasks"], 4)
        self.assertEqual(report["fewer_than_three"], 2)
        self.assertEqual(report["excluded_tasks"], 0)
        self.assertEqual(report["assignments"], 12)
        self.assertAlmostEqual(report["observed"] or 0, 2 / 3)
        self.assertEqual(report["expected"], 0.5)
        self.assertAlmostEqual(report["kappa"] or 0, 1 / 3)
        per_label = {row["label"]: row for row in report["per_label"]}
        self.assertEqual(per_label["positive"]["assignments"], 6)
        self.assertEqual(per_label["positive"]["share"], 0.5)
        self.assertEqual(per_label["negative"]["assignments"], 6)

        status, page = self.day.get(f"/batch/{batch_id}/fleiss")
        self.assertEqual(status, 200)
        for text in ("0.6667", "0.5000", "0.3333", "Fleiss", "1971"):
            self.assertIn(text, page)
        status, page = self.day.get(f"/batch/{batch_id}/disagreements")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{batch_id}/fleiss", page)

        status, raw, _ = self.day.request("GET", f"/batch/{batch_id}/fleiss.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        summary = {r["measure"]: r["value"] for r in rows if r["kind"] == "summary"}
        self.assertEqual(summary["included_tasks"], "4")
        self.assertEqual(summary["fewer_than_three"], "2")
        self.assertEqual(summary["observed_agreement"], "0.6667")
        self.assertEqual(summary["expected_agreement"], "0.5000")
        self.assertEqual(summary["fleiss_kappa"], "0.3333")
        labels = {r["measure"]: r for r in rows if r["kind"] == "label"}
        self.assertEqual(labels["positive"]["value"], "6")
        self.assertEqual(labels["positive"]["share"], "0.5000")

    def test_degenerate_and_two_rater_are_undefined(self) -> None:
        same = self.import_batch(
            "all-positive",
            [
                ("S1", [(11, "positive"), (12, "positive"), (13, "positive")]),
                ("S2", [(11, "positive"), (12, "positive"), (13, "positive")]),
            ],
        )
        report = self.store.fleiss_kappa(same)
        self.assertEqual(report["included_tasks"], 2)
        self.assertEqual(report["observed"], 1.0)
        self.assertEqual(report["expected"], 1.0)
        self.assertIsNone(report["kappa"])
        status, page = self.day.get(f"/batch/{same}/fleiss")
        self.assertEqual(status, 200)
        self.assertIn("undefined", page)

        pairs = self.import_batch(
            "two-raters",
            [
                ("P1", [(11, "positive"), (12, "positive")]),
                ("P2", [(11, "negative"), (12, "positive")]),
            ],
        )
        report = self.store.fleiss_kappa(pairs)
        self.assertEqual(report["included_tasks"], 0)
        self.assertEqual(report["fewer_than_three"], 2)
        self.assertIsNone(report["observed"])
        self.assertIsNone(report["expected"])
        self.assertIsNone(report["kappa"])
        status, raw, _ = self.day.request("GET", f"/batch/{pairs}/fleiss.csv")
        self.assertEqual(status, 200)
        self.assertIn("undefined", raw.decode())

    def test_detection_batch_refused_by_name(self) -> None:
        result = parse_csv("id,text\nD1,one\n", ["positive", "negative"])
        batch_id, _ = self.store.create_batch_from_import(
            "boxes", "detection", ["positive", "negative"], "csv", result
        )
        assert isinstance(batch_id, int)
        with self.assertRaises(StoreError) as ctx:
            self.store.fleiss_kappa(batch_id)
        self.assertIn("detection", str(ctx.exception))
        status, raw, _ = self.day.request("GET", f"/batch/{batch_id}/fleiss.csv")
        self.assertEqual(status, 400)
        self.assertIn("detection", raw.decode())


if __name__ == "__main__":
    unittest.main()
