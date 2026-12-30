"""Label Studio predictions shape: a list is set aside and counted;
anything else present is refused by name, never silently dropped."""

import json
import unittest

from labelward.import_common import ImportResult
from labelward.importers import parse_label_studio

LABELS = ["cedar866", "pine866"]
NAMES = {"1": "Nour866"}


def task(
    task_id: int, predictions_marker: bool, predictions: object = None
) -> dict[str, object]:
    record: dict[str, object] = {
        "id": task_id,
        "data": {"text": f"task {task_id} text866"},
        "annotations": [
            {
                "completed_by": 1,
                "result": [{"type": "choices", "value": {"choices": ["cedar866"]}}],
            }
        ],
    }
    if predictions_marker:
        record["predictions"] = predictions
    return record


def parse(records: list[dict[str, object]]) -> ImportResult:
    return parse_label_studio(json.dumps(records), LABELS, annotator_map=NAMES)


class PredictionsShapeTest(unittest.TestCase):
    def test_non_list_predictions_refused_by_name(self) -> None:
        for bad in ({"model": "m866"}, "m866", 866, True):
            with self.subTest(predictions=bad):
                result = parse([task(86601, True, bad)])
                self.assertEqual(result["items"], [])
                self.assertEqual(result["records_read"], 1)
                self.assertEqual(result["records_rejected"], 1)
                self.assertEqual(result["annotations_imported"], 0)
                joined = " ".join(result["errors"])
                self.assertIn("record 1 (id 86601)", joined)
                self.assertIn("predictions", joined)
                self.assertIn("not a list", joined)
                self.assertIn("record rejected", joined)

    def test_bad_record_rejected_good_record_still_imports(self) -> None:
        result = parse([task(86602, True, {"model": "m866"}), task(86603, False)])
        self.assertEqual([item["external_id"] for item in result["items"]], ["86603"])
        self.assertEqual(result["records_read"], 2)
        self.assertEqual(result["records_rejected"], 1)
        self.assertIn("record 1 (id 86602)", " ".join(result["errors"]))

    def test_list_predictions_set_aside_and_counted(self) -> None:
        result = parse([task(86604, True, [{"model": "m866"}, {"model": "n866"}])])
        self.assertEqual(result["errors"], [])
        self.assertEqual(len(result["items"]), 1)
        self.assertEqual(result["annotations_imported"], 1)
        self.assertTrue(
            any("2 model prediction(s)" in w for w in result["warnings"]),
            result["warnings"],
        )

    def test_absent_or_null_predictions_import_without_warning(self) -> None:
        for record in (task(86605, False), task(86606, True, None)):
            with self.subTest(record_id=record["id"]):
                result = parse([record])
                self.assertEqual(result["errors"], [])
                self.assertEqual(len(result["items"]), 1)
                self.assertFalse(
                    any("prediction" in w for w in result["warnings"]),
                    result["warnings"],
                )


if __name__ == "__main__":
    unittest.main()
