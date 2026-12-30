"""Set-aside prediction/draft entries are counted only for
records that import, and a JSON-MIN record's predictions stay out
of its flattened metadata."""

import json
import unittest

from labelward.import_common import ImportResult
from labelward.importers import parse_label_studio

LABELS = ["cedar2855", "pine2855"]
NAMES = {"1": "Nour2855"}


def task(task_id: int, **extra: object) -> dict[str, object]:
    record: dict[str, object] = {
        "id": task_id,
        "data": {"text": f"task {task_id} text2855"},
        "annotations": [
            {
                "completed_by": 1,
                "result": [{"type": "choices", "value": {"choices": ["cedar2855"]}}],
            }
        ],
    }
    record.update(extra)
    return record


def parse(records: list[dict[str, object]]) -> ImportResult:
    return parse_label_studio(json.dumps(records), LABELS, annotator_map=NAMES)


class PredictionDraftEntriesTest(unittest.TestCase):
    def test_rejected_record_entries_not_counted(self) -> None:
        result = parse(
            [
                task(
                    285521,
                    predictions=[{"model": "m2855"}, {"model": "n2855"}],
                    drafts=[{"completed_by": 1, "result": []}],
                    annotations=[
                        {
                            "completed_by": 1,
                            "result": [
                                {
                                    "type": "choices",
                                    "value": {"choices": ["ghost2855"]},
                                }
                            ],
                        }
                    ],
                ),
                task(285522, predictions=[{"model": "m2855"}], drafts=["bad2855"]),
                task(285523, predictions=[{"model": "m2855"}]),
            ]
        )
        self.assertEqual([item["external_id"] for item in result["items"]], ["285523"])
        self.assertEqual(result["records_read"], 3)
        self.assertEqual(result["records_rejected"], 2)
        prediction_warnings = [w for w in result["warnings"] if "prediction" in w]
        self.assertEqual(len(prediction_warnings), 1, result["warnings"])
        self.assertIn("1 model prediction(s)", prediction_warnings[0])
        self.assertFalse(any("draft(s)" in w for w in result["warnings"]))

    def test_json_min_predictions_out_of_metadata(self) -> None:
        record: dict[str, object] = {
            "id": 285531,
            "text": "json min text2855",
            "label": ["cedar2855"],
            "annotator": 1,
            "predictions": [{"model": "m2855"}],
        }
        result = parse([record])
        self.assertEqual(result["errors"], [])
        self.assertEqual(len(result["items"]), 1)
        self.assertNotIn("predictions", result["items"][0]["metadata"])
        self.assertTrue(
            any("1 model prediction(s)" in w for w in result["warnings"]),
            result["warnings"],
        )


if __name__ == "__main__":
    unittest.main()
