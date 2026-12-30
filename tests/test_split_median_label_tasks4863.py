"""Median final tasks per label beside the split counts (4863).

Finals per label 10, 6, 4: ordered 4, 6, 10, so the median is
6.00. Finals per label 6, 3, 2, 1: ordered 1, 2, 3, 6, so the
median is (2 + 3) / 2 = 2.50. An empty population has no median:
undefined, never zero.
"""

import csv
import io
import json
import unittest

from tests.http_helper import HttpDay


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


class SplitMedianLabelTasksTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def _batch(self, name: str, labels: list[str]) -> int:
        label_set = "\n".join(sorted(set(labels)))
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": name,
                "format": "label_studio",
                "task_type": "classification",
                "label_set": label_set,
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
            plain_file(len(labels)),
        )
        self.assertEqual(status, 303)
        self.assertNotIn("err=", location or "")
        batch_id = int(max(batch["id"] for batch in self.store.list_batches()))
        sara, _ = self.store.add_labeler(f"Sara {name}")
        omar, _ = self.store.add_labeler(f"Omar {name}")
        self.store.assign_batch(batch_id, [sara["id"], omar["id"]], len(labels))
        for labeler in (sara, omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                if assignment["batch_id"] != batch_id:
                    continue
                index = int(assignment["external_id"][1:]) - 1
                self.store.submit(assignment["id"], [{"label": labels[index]}])
        return batch_id

    def test_median_final_tasks_per_label(self) -> None:
        labels = ["positive"] * 10 + ["negative"] * 6 + ["neutral"] * 4
        batch_id = self._batch("median-batch", labels)
        report = self.store.dataset_split(batch_id, "50", "25", "25", "7", "yes")
        self.assertEqual(report["median_final_tasks_per_label"], "6.00")
        query = "train=50&validation=25&test=25&seed=7&stratified=yes"
        status, page = self.day.get(f"/batch/{batch_id}/split?{query}")
        self.assertEqual(status, 200)
        self.assertIn("Median final tasks per label: 6.00", page)
        status, sheet = self.day.get(f"/batch/{batch_id}/split/print?{query}")
        self.assertEqual(status, 200)
        self.assertIn("Median final tasks per label: 6.00", sheet)
        status, content = self.day.get(f"/batch/{batch_id}/split.csv?{query}")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(content)))
        self.assertEqual(len(rows), 20)
        for row in rows:
            self.assertEqual(row["median_final_tasks_per_label"], "6.00")

    def test_even_label_count_median(self) -> None:
        labels = ["cat"] * 6 + ["dog"] * 3 + ["bird"] * 2 + ["fish"]
        batch_id = self._batch("even-batch", labels)
        report = self.store.dataset_split(batch_id, "50", "25", "25", "7", "no")
        self.assertEqual(report["median_final_tasks_per_label"], "2.50")

    def test_empty_population_undefined(self) -> None:
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "unlabelled-batch",
                "format": "label_studio",
                "task_type": "classification",
                "label_set": "positive",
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
            plain_file(1),
        )
        self.assertEqual(status, 303)
        self.assertNotIn("err=", location or "")
        empty_id = int(max(batch["id"] for batch in self.store.list_batches()))
        report = self.store.dataset_split(empty_id, "50", "25", "25", "7", "no")
        self.assertEqual(report["population"], 0)
        self.assertIsNone(report["median_final_tasks_per_label"])
        query = "train=50&validation=25&test=25&seed=7&stratified=no"
        status, page = self.day.get(f"/batch/{empty_id}/split?{query}")
        self.assertEqual(status, 200)
        self.assertIn("Median final tasks per label: undefined", page)
        status, sheet = self.day.get(f"/batch/{empty_id}/split/print?{query}")
        self.assertEqual(status, 200)
        self.assertIn("Median final tasks per label: undefined", sheet)


if __name__ == "__main__":
    unittest.main()
