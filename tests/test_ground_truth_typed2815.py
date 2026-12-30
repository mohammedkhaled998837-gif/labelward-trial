"""Label Studio ground_truth: a reference answer is set aside with a
warning, never counted as labeler work; a non-boolean is refused."""

import json
import unittest

from labelward.import_common import ImportResult
from labelward.importers import parse_label_studio

LABELS = ["positive2815", "negative2815"]
NAMES = {"1": "Sara2815", "2": "Omar2815"}


def ann(
    completed_by: int, label: str, marker: bool, ground_truth: object = None
) -> dict[str, object]:
    entry: dict[str, object] = {
        "completed_by": completed_by,
        "result": [{"type": "choices", "value": {"choices": [label]}}],
    }
    if marker:
        entry["ground_truth"] = ground_truth
    return entry


def task(task_id: int, annotations: list[dict[str, object]]) -> dict[str, object]:
    return {
        "id": task_id,
        "data": {"text": f"task {task_id} text2815"},
        "annotations": annotations,
    }


def parse(records: list[dict[str, object]]) -> ImportResult:
    return parse_label_studio(json.dumps(records), LABELS, annotator_map=NAMES)


class GroundTruthTypedTest(unittest.TestCase):
    def test_non_boolean_ground_truth_refused_by_name(self) -> None:
        # Hand count: 5 poisoned records, 0 items, 5 rejected,
        # 5 label entries read and rejected, each value named.
        records = [
            task(281501 + i, [ann(1, "positive2815", True, bad)])
            for i, bad in enumerate(("true", 1, 0, None, [True]))
        ]
        result = parse(records)
        self.assertEqual(result["items"], [])
        self.assertEqual(result["records_read"], 5)
        self.assertEqual(result["records_rejected"], 5)
        self.assertEqual(result["annotations_read"], 5)
        self.assertEqual(result["annotations_imported"], 0)
        self.assertEqual(result["annotations_rejected"], 5)
        joined = " ".join(result["errors"])
        for typed in (
            "'true'",
            "ground_truth 1 ",
            "ground_truth 0 ",
            "ground_truth None",
            "ground_truth [True]",
        ):
            self.assertIn(typed, joined)
        self.assertIn("record rejected", joined)

    def test_ground_truth_set_aside_ordinary_work_imports(self) -> None:
        # Hand count: 5 records, 0 rejected, 5 items, annotations
        # read 6, imported 2 (Sara on tasks 1 and 3), set aside 4,
        # cancelled 0.
        cancelled_ground = ann(2, "negative2815", True, True)
        cancelled_ground["was_cancelled"] = True
        records: list[dict[str, object]] = [
            task(
                281511,
                [
                    ann(1, "positive2815", True, False),
                    ann(2, "negative2815", True, True),
                ],
            ),
            task(281512, [ann(99, "negative2815", True, True)]),
            task(281513, [ann(1, "positive2815", False)]),
            {
                "id": 281514,
                "text": "task 281514 text2815",
                "label": ["negative2815"],
                "annotator": 99,
                "ground_truth": True,
            },
            task(281515, [cancelled_ground]),
        ]
        result = parse(records)
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["records_read"], 5)
        self.assertEqual(result["records_rejected"], 0)
        self.assertEqual(len(result["items"]), 5)
        self.assertEqual(result["annotations_read"], 6)
        self.assertEqual(result["annotations_imported"], 2)
        self.assertEqual(result["annotations_rejected"], 4)
        self.assertEqual(result["annotations_cancelled"], 0)
        kept = [
            (item["external_id"], a["annotator"], a["label"])
            for item in result["items"]
            for a in item["annotations"]
        ]
        self.assertEqual(
            kept,
            [
                ("281511", "Sara2815", "positive2815"),
                ("281513", "Sara2815", "positive2815"),
            ],
        )
        ground_warnings = [
            w for w in result["warnings"] if "ground_truth" in w or "ground truth" in w
        ]
        self.assertEqual(len(ground_warnings), 4, result["warnings"])
        for task_id in ("281511", "281512", "281514", "281515"):
            self.assertTrue(any(task_id in w for w in ground_warnings), ground_warnings)


if __name__ == "__main__":
    unittest.main()
