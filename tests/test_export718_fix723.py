import json
import unittest

from labelward.exporters import export_coco, export_label_studio


class FakeStore:
    def get_batch(self, batch_id: int) -> dict[str, object]:
        return {
            "name": "batch723",
            "created_at": "2026-12-29",
            "label_from_name": "label",
            "task_type": "detection",
            "label_set": ["cat"],
        }


def state(external_id: str) -> dict[str, object]:
    return {
        "item": {
            "external_id": external_id,
            "text": "x",
            "image": "im.jpg",
            "width": 100,
            "height": 100,
            "metadata": {},
        },
        "final": {
            "label": "cat",
            "annotations": [
                {"label": "cat", "bbox": [0, 0, 10, 10], "coord": "pixels"}
            ],
            "by": "Ann",
            "provenance": "single",
            "reason": "",
        },
        "all_submissions": [],
    }


IDS = ["٧١٨", "718", "²", "9" * 5000, "0718", "x723", "1"]


class ExportIdTests(unittest.TestCase):
    def test_label_studio_ids_unique_and_external_preserved(self) -> None:
        tasks = json.loads(export_label_studio(FakeStore(), 1, [state(i) for i in IDS]))
        ids = [t["id"] for t in tasks]
        self.assertEqual(len(ids), len(set(ids)), ids)
        by_external = {t["data"].get("external_id"): t["id"] for t in tasks}
        # Only canonical safe ASCII converts, without external_id duplication loss.
        self.assertIn(718, ids)
        self.assertIn(1, ids)
        for original in ["٧١٨", "²", "9" * 5000, "0718", "x723"]:
            self.assertIn(original, by_external)

    def test_coco_ids_unique_and_external_preserved(self) -> None:
        doc = json.loads(export_coco(FakeStore(), 1, [state(i) for i in IDS]))
        ids = [im["id"] for im in doc["images"]]
        self.assertEqual(len(ids), len(set(ids)), ids)
        externals = [im.get("external_id") for im in doc["images"]]
        for original in ["٧١٨", "²", "9" * 5000, "0718", "x723"]:
            self.assertIn(original, externals)
        ann_ids = [a["image_id"] for a in doc["annotations"]]
        self.assertEqual(ann_ids, ids)


if __name__ == "__main__":
    unittest.main()
