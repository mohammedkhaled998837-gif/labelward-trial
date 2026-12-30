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

    def test_withdrawn_namesake_not_credited_for_agreed_final(self) -> None:
        # By hand: the agreed final is by Mona Lisa (id 9) and Sara
        # (id 10); Mona (id 7) withdrew and is a different person, so
        # the export credits the first standing submitter, id 9.
        agreed = state("task-1")
        agreed["final"] = {
            "label": "cat",
            "annotations": [
                {"label": "cat", "bbox": [0, 0, 10, 10], "coord": "pixels"}
            ],
            "by": "Mona Lisa, Sara",
            "provenance": "agreed",
            "reason": "",
        }
        agreed["all_submissions"] = [
            {"labeler_id": 7, "labeler_name": "Mona", "status": "withdrawn"},
            {"labeler_id": 9, "labeler_name": "Mona Lisa", "status": "active"},
            {"labeler_id": 10, "labeler_name": "Sara", "status": "active"},
        ]
        tasks = json.loads(export_label_studio(FakeStore(), 1, [agreed]))
        annotation = tasks[0]["annotations"][0]
        self.assertEqual(annotation["completed_by"], 9)
        self.assertEqual(annotation["completed_by_name"], "Mona Lisa")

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
