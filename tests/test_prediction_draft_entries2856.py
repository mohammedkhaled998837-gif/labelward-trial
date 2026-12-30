"""Predictions/drafts entries read as written: an entry that is not
an object rejects the record by name instead of being counted as a
set-aside prediction/draft in silence."""

import json
import unittest

from labelward.import_common import ImportResult
from labelward.importers import parse_label_studio

LABELS = ["cedar2856", "pine2856"]
NAMES = {"1": "Nour2856"}


def task(task_id: int, **extra: object) -> dict[str, object]:
    record: dict[str, object] = {
        "id": task_id,
        "data": {"text": f"task {task_id} text2856"},
        "annotations": [
            {
                "completed_by": 1,
                "result": [{"type": "choices", "value": {"choices": ["cedar2856"]}}],
            }
        ],
    }
    record.update(extra)
    return record


def parse(records: list[dict[str, object]]) -> ImportResult:
    return parse_label_studio(json.dumps(records), LABELS, annotator_map=NAMES)


class PredictionDraftEntriesTest(unittest.TestCase):
    def test_non_object_prediction_entries_refused_by_name(self) -> None:
        bad_entries: list[object] = ["x2856", 42, None, ["p2856"], True]
        records = [
            task(285601 + index, predictions=[entry])
            for index, entry in enumerate(bad_entries)
        ]
        result = parse(records)
        self.assertEqual(result["records_read"], 5)
        self.assertEqual(result["items"], [])
        self.assertEqual(result["records_rejected"], 5)
        self.assertEqual(result["annotations_read"], 5)
        self.assertEqual(result["annotations_imported"], 0)
        self.assertEqual(result["annotations_rejected"], 5)
        joined = " ".join(result["errors"])
        for entry in bad_entries:
            self.assertIn(f"predictions entry 1 {entry!r}", joined)
        self.assertFalse(
            any("prediction(s)" in w for w in result["warnings"]),
            result["warnings"],
        )

    def test_non_object_draft_entry_refused_by_name(self) -> None:
        result = parse([task(285611, drafts=[{"model": "m2856"}, "wip2856"])])
        self.assertEqual(result["items"], [])
        self.assertEqual(result["records_rejected"], 1)
        self.assertEqual(result["annotations_imported"], 0)
        self.assertIn("drafts entry 2 'wip2856'", " ".join(result["errors"]))
        self.assertFalse(
            any("draft(s)" in w for w in result["warnings"]),
            result["warnings"],
        )

    def test_object_entries_set_aside_and_counted(self) -> None:
        result = parse(
            [
                task(
                    285621,
                    predictions=[{"model": "m2856"}, {"model": "n2856"}],
                    drafts=[{"result": []}],
                ),
                task(285622, predictions=[], drafts=[]),
            ]
        )
        self.assertEqual(result["errors"], [])
        self.assertEqual(len(result["items"]), 2)
        self.assertEqual(result["annotations_imported"], 2)
        self.assertTrue(
            any("2 model prediction(s)" in w for w in result["warnings"]),
            result["warnings"],
        )
        self.assertTrue(
            any("1 draft(s)" in w for w in result["warnings"]),
            result["warnings"],
        )


if __name__ == "__main__":
    unittest.main()
