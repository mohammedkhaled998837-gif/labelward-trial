"""Train/validation/test split, hand-calculated first (sheet 2929).

20 finals: positive 10, negative 6, neutral 4. Shares 50/25/25.
Not stratified: 10/5/5. Stratified per label (largest remainder,
ties train > validation > test): positive 5/3/2, negative 3/2/1,
neutral 2/1/1, totals 10/6/4. Same seed reproduces the assignment.
No share, seed, or stratification choice is assumed.
"""

import csv
import io
import json
import unittest

from labelward.store_common import StoreError
from tests.http_helper import HttpDay

LABELS = ["positive"] * 10 + ["negative"] * 6 + ["neutral"] * 4


def plain_file(count: int) -> bytes:
    return json.dumps(
        [
            {
                "id": f"S{no:02d}",
                "data": {"text": f"split message {no}"},
                "annotations": [],
                "predictions": [],
            }
            for no in range(1, count + 1)
        ]
    ).encode()


class SplitTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "split-batch",
                "format": "label_studio",
                "task_type": "classification",
                "label_set": "positive\nnegative\nneutral",
                "encoding": "utf-8",
                "text_field": "text",
                "image_field": "image",
                "label_from_name": "sentiment",
                "date_field": "",
                "annotator_map": "",
                "date_order": "unambiguous",
            },
            "batch_file",
            "split.json",
            plain_file(20),
        )
        self.assertEqual(status, 303)
        self.assertNotIn("err=", location or "")
        self.batch_id = self.store.list_batches()[0]["id"]
        self.sara, _ = self.store.add_labeler("Sara")
        self.omar, _ = self.store.add_labeler("Omar")
        self.store.assign_batch(self.batch_id, [self.sara["id"], self.omar["id"]], 20)
        items = {i["external_id"]: i for i in self.store.list_items(self.batch_id)}
        for labeler in (self.sara, self.omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                index = int(assignment["external_id"][1:]) - 1
                self.store.submit(assignment["id"], [{"label": LABELS[index]}])
        self.assertEqual(len(items), 20)

    def tearDown(self) -> None:
        self.day.close()

    def test_not_stratified_counts_and_reproducibility(self) -> None:
        report = self.store.dataset_split(self.batch_id, "50", "25", "25", "7", "no")
        self.assertEqual(report["population"], 20)
        self.assertEqual(report["counts"], {"train": 10, "validation": 5, "test": 5})
        again = self.store.dataset_split(self.batch_id, "50", "25", "25", "7", "no")
        self.assertEqual(report["rows"], again["rows"])
        assigned = [r["external_id"] for r in report["rows"]]
        self.assertEqual(len(set(assigned)), 20)

    def test_stratified_counts_per_label(self) -> None:
        report = self.store.dataset_split(self.batch_id, "50", "25", "25", "7", "yes")
        self.assertEqual(report["counts"], {"train": 10, "validation": 6, "test": 4})
        per_label: dict[str, dict[str, int]] = {}
        for row in report["rows"]:
            per_label.setdefault(row["final_label"], {})[row["split"]] = (
                per_label.setdefault(row["final_label"], {}).get(row["split"], 0) + 1
            )
        self.assertEqual(
            per_label["positive"], {"train": 5, "validation": 3, "test": 2}
        )
        self.assertEqual(
            per_label["negative"], {"train": 3, "validation": 2, "test": 1}
        )
        self.assertEqual(per_label["neutral"], {"train": 2, "validation": 1, "test": 1})

    def test_declared_inputs_required(self) -> None:
        for args in (
            ("", "25", "25", "7", "no"),
            ("50", "25", "20", "7", "no"),
            ("50", "25", "25", "", "no"),
            ("50", "25", "25", "7", ""),
            ("fifty", "25", "25", "7", "no"),
        ):
            with self.assertRaises(StoreError, msg=str(args)):
                self.store.dataset_split(self.batch_id, *args)

    def test_screen_and_export(self) -> None:
        status, page = self.day.get(f"/batch/{self.batch_id}/split")
        self.assertEqual(status, 200)
        self.assertIn("train", page.lower())
        self.assertNotIn("checked", page)
        status, _ = self.day.get(f"/batch/{self.batch_id}/split.csv")
        self.assertEqual(status, 400)
        status, content = self.day.get(
            f"/batch/{self.batch_id}/split.csv"
            "?train=50&validation=25&test=25&seed=7&stratified=yes"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(content)))
        self.assertEqual(len(rows), 20)
        self.assertTrue(all(r["seed"] == "7" for r in rows))
        self.assertTrue(all(r["stratified"] == "yes" for r in rows))
        splits = [r["split"] for r in rows]
        self.assertEqual(splits.count("train"), 10)
        self.assertEqual(splits.count("validation"), 6)
        self.assertEqual(splits.count("test"), 4)
        status, page = self.day.get(
            f"/batch/{self.batch_id}/split"
            "?train=50&validation=25&test=25&seed=7&stratified=yes"
        )
        self.assertEqual(status, 200)
        self.assertIn("validation", page.lower())
