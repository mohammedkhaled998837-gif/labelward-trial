"""Label Studio drafts read as written: unfinished work is set aside
and counted, never counted as a label and never dropped in silence;
a drafts value that is not a list is refused by name."""

import json
import unittest

from labelward.import_common import ImportResult
from labelward.importers import parse_label_studio

LABELS = ["cedar2822", "pine2822"]
NAMES = {"1": "Nour2822"}


def task(task_id: int, drafts_marker: bool, drafts: object = None) -> dict[str, object]:
    record: dict[str, object] = {
        "id": task_id,
        "data": {"text": f"task {task_id} text2822"},
        "annotations": [
            {
                "completed_by": 1,
                "result": [{"type": "choices", "value": {"choices": ["cedar2822"]}}],
            }
        ],
    }
    if drafts_marker:
        record["drafts"] = drafts
    return record


def parse(records: list[dict[str, object]]) -> ImportResult:
    return parse_label_studio(json.dumps(records), LABELS, annotator_map=NAMES)


class DraftsReadAsWrittenTest(unittest.TestCase):
    def test_non_list_drafts_refused_by_name(self) -> None:
        bad_values: list[object] = [{"wip": True}, "wip2822", 2822, True, 2.5]
        records = [
            task(282201 + offset, True, bad) for offset, bad in enumerate(bad_values)
        ]
        result = parse(records)
        self.assertEqual(result["items"], [])
        self.assertEqual(result["records_read"], 5)
        self.assertEqual(result["records_rejected"], 5)
        self.assertEqual(result["annotations_imported"], 0)
        joined = " ".join(result["errors"])
        for offset in range(5):
            self.assertIn(f"record {offset + 1} (id {282201 + offset})", joined)
        self.assertEqual(joined.count("drafts is not a list"), 5)
        self.assertFalse(any("draft" in w for w in result["warnings"]))

    def test_list_drafts_set_aside_and_counted(self) -> None:
        draft = {
            "completed_by": 1,
            "result": [{"type": "choices", "value": {"choices": ["pine2822"]}}],
        }
        result = parse(
            [
                task(282211, True, [draft, draft]),
                task(282212, True, []),
                task(282213, False),
                task(282214, True, None),
            ]
        )
        self.assertEqual(result["errors"], [])
        self.assertEqual(len(result["items"]), 4)
        # Only the four real annotations count; draft labels never do.
        self.assertEqual(result["annotations_imported"], 4)
        draft_warnings = [w for w in result["warnings"] if "draft" in w]
        self.assertEqual(len(draft_warnings), 1, result["warnings"])
        self.assertIn("2 draft(s)", draft_warnings[0])
        self.assertIn("set aside", draft_warnings[0])

    def test_bad_record_rejected_good_record_still_imports(self) -> None:
        result = parse([task(282221, True, "wip2822"), task(282222, False)])
        self.assertEqual([item["external_id"] for item in result["items"]], ["282222"])
        self.assertEqual(result["records_read"], 2)
        self.assertEqual(result["records_rejected"], 1)
        self.assertIn("record 1 (id 282221)", " ".join(result["errors"]))


if __name__ == "__main__":
    unittest.main()
