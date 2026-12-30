"""Label Studio annotation `task` link: an annotation naming another
task is refused by name, never counted on the enclosing record."""

import json
import unittest

from labelward.import_common import ImportResult
from labelward.importers import parse_label_studio

LABELS = ["positive2835", "negative2835"]
NAMES = {"1": "Sara2835", "2": "Omar2835"}
ABSENT = object()


def ann(label: str, link: object = ABSENT, **extra: object) -> dict[str, object]:
    entry: dict[str, object] = {
        "completed_by": 1,
        "result": [{"type": "choices", "value": {"choices": [label]}}],
    }
    if link is not ABSENT:
        entry["task"] = link
    entry.update(extra)
    return entry


def task(task_id: object, annotations: list[dict[str, object]]) -> dict[str, object]:
    return {
        "id": task_id,
        "data": {"text": f"task {task_id} text2835"},
        "annotations": annotations,
    }


def parse(records: list[dict[str, object]]) -> ImportResult:
    return parse_label_studio(json.dumps(records), LABELS, annotator_map=NAMES)


class AnnotationTaskLinkTest(unittest.TestCase):
    def test_mismatched_or_poisoned_link_refused_by_name(self) -> None:
        # Hand count: 5 poisoned records, 0 items, 5 rejected,
        # 5 label entries read and rejected, each link named.
        records = [
            task(283501, [ann("positive2835", 283599)]),
            task(283502, [ann("positive2835", "other-task2835")]),
            task(283503, [ann("positive2835", True)]),
            task(283504, [ann("positive2835", 2.5)]),
            task(283505, [ann("positive2835", "283505\x0b")]),
        ]
        result = parse(records)
        self.assertEqual(result["items"], [])
        self.assertEqual(result["records_read"], 5)
        self.assertEqual(result["records_rejected"], 5)
        self.assertEqual(result["annotations_read"], 5)
        self.assertEqual(result["annotations_imported"], 0)
        self.assertEqual(result["annotations_rejected"], 5)
        joined = " ".join(result["errors"])
        for typed in ("283599", "'other-task2835'", "True", "2.5", "U+000B"):
            self.assertIn(typed, joined)
        self.assertIn("record rejected", joined)

    def test_matching_absent_and_null_links_import(self) -> None:
        # Hand count: 5 records, 0 rejected, 5 items, 5 annotations
        # read and imported; 539/"539" and case variants are one task.
        records = [
            task(283507, [ann("positive2835", 283507)]),
            task("Task-283508", [ann("negative2835", "task-283508")]),
            task(283509, [ann("positive2835", "283509")]),
            task(283510, [ann("negative2835")]),
            task(283511, [ann("positive2835", None)]),
        ]
        result = parse(records)
        self.assertEqual(result["errors"], [])
        self.assertEqual(len(result["items"]), 5)
        self.assertEqual(result["records_rejected"], 0)
        self.assertEqual(result["annotations_read"], 5)
        self.assertEqual(result["annotations_imported"], 5)
        self.assertEqual(result["annotations_rejected"], 0)

    def test_cancelled_and_ground_truth_links_read_too(self) -> None:
        # Hand count: a cancelled and a ground_truth annotation whose
        # link names another task are refused, not set aside; the
        # clean record beside them imports. 3 read, 1 item,
        # 2 rejected records, annotations 3 read / 1 imported /
        # 2 rejected / 0 cancelled.
        records = [
            task(
                283521,
                [ann("positive2835", 283599, was_cancelled=True)],
            ),
            task(
                283522,
                [ann("positive2835", 283599, ground_truth=True)],
            ),
            task(283523, [ann("negative2835", 283523)]),
        ]
        result = parse(records)
        self.assertEqual(len(result["items"]), 1)
        self.assertEqual(result["records_read"], 3)
        self.assertEqual(result["records_rejected"], 2)
        self.assertEqual(result["annotations_read"], 3)
        self.assertEqual(result["annotations_imported"], 1)
        self.assertEqual(result["annotations_rejected"], 2)
        self.assertEqual(result["annotations_cancelled"], 0)
        self.assertNotIn(
            "ground_truth annotation set aside", " ".join(result["warnings"])
        )


if __name__ == "__main__":
    unittest.main()
