"""Annotation lead_time arriving in a Label Studio file is read as written.

``lead_time`` is the seconds the labeler spent, named in the export
shape. It used to be dropped in silence, so the timing the file
carries never reached the batch, and a value that is not a number
of seconds at all was not even read. A present lead_time must be a
finite JSON number not below 0 and is carried exactly in the
annotation extra, refused by name otherwise; absent and null stay
absent.
"""

import json
import unittest

from labelward.importers import parse_label_studio

LABELS = ["positive", "negative"]


def ann(lead_time: object, name: str = "Sara") -> dict[str, object]:
    annotation: dict[str, object] = {
        "completed_by_name": name,
        "result": [{"type": "choices", "value": {"choices": ["positive"]}}],
    }
    if lead_time is not None:
        annotation["lead_time"] = lead_time
    return annotation


def task(task_id: int, annotations: list[dict[str, object]]) -> dict[str, object]:
    return {
        "id": task_id,
        "data": {"text": f"task {task_id} hello world"},
        "annotations": annotations,
    }


class LeadTimeTypedTest(unittest.TestCase):
    def test_poisoned_lead_times_rejected_by_record(self) -> None:
        content = json.dumps(
            [
                task(1, [ann("12.5")]),
                task(2, [ann(True)]),
                task(3, [ann([12.5])]),
                task(4, [ann(-1)]),
                task(5, [ann("fast")]),
            ]
        )
        result = parse_label_studio(content, LABELS)
        # Hand count: 5 records, 5 label entries read; every record
        # carries a lead_time that is not seconds, so every record
        # is rejected by name and nothing imports.
        self.assertEqual(result["records_read"], 5)
        self.assertEqual(result["records_rejected"], 5)
        self.assertEqual(result["annotations_read"], 5)
        self.assertEqual(result["annotations_imported"], 0)
        self.assertEqual(result["annotations_rejected"], 5)
        self.assertEqual(result["items"], [])
        errors = "\n".join(result["errors"])
        for needle in (
            "record 1",
            "lead_time '12.5'",
            "record 2",
            "lead_time True",
            "record 3",
            "[12.5]",
            "record 4",
            "lead_time -1",
            "record 5",
            "lead_time 'fast'",
        ):
            self.assertIn(needle, errors)

    def test_clean_absent_and_null_lead_times_import_exactly(self) -> None:
        null_ann = ann(None, "Layla")
        null_ann["lead_time"] = None
        content = json.dumps(
            [
                task(1, [ann(12.5)]),
                task(2, [ann(0, "Omar")]),
                task(3, [ann(None, "Mona")]),
                task(4, [null_ann]),
            ]
        )
        result = parse_label_studio(content, LABELS)
        # Hand count: 4 records, 4 imported, 0 rejected; the stored
        # lead_time is exactly as written, absent and null stay None.
        self.assertEqual(result["records_read"], 4)
        self.assertEqual(result["records_rejected"], 0)
        self.assertEqual(result["annotations_imported"], 4)
        lead_times = [
            item["annotations"][0]["extra"]["lead_time"] for item in result["items"]
        ]
        self.assertEqual(lead_times, [12.5, 0, None, None])

    def test_json_min_and_cancelled_lead_times_carried(self) -> None:
        cancelled = ann(3.5, "Omar")
        cancelled["was_cancelled"] = True
        content = json.dumps(
            [
                {
                    "id": 1,
                    "text": "task 1 hello world",
                    "label": ["positive"],
                    "annotator": 7,
                    "lead_time": 7.25,
                },
                task(2, [ann(9.5), cancelled]),
            ]
        )
        result = parse_label_studio(content, LABELS, annotator_map={"7": "Sara"})
        # Hand count: JSON-MIN record imports with lead_time 7.25
        # carried; task 2 imports one label (9.5) and one cancelled
        # annotation (3.5 carried, never counted as a label).
        self.assertEqual(result["records_rejected"], 0)
        self.assertEqual(result["annotations_imported"], 2)
        self.assertEqual(result["annotations_cancelled"], 1)
        self.assertEqual(
            result["items"][0]["annotations"][0]["extra"]["lead_time"], 7.25
        )
        kept = result["items"][1]["annotations"]
        self.assertEqual([a["extra"]["lead_time"] for a in kept], [9.5, 3.5])
        self.assertTrue(kept[1]["cancelled"])
