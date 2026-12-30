"""Task project arriving in a Label Studio file is read as written.

A record's project used to be dropped in silence: unlike the task
timestamps, which are checked and carried into item metadata, a
clean project never reached metadata or delivery, and a blank,
control-carrying, or non-id one was not even read. A present
project must be a whole JSON number or non-blank text without
control characters (except tab), refused by name otherwise;
absent stays absent and a clean value imports exactly into
metadata.
"""

import json
import unittest

from labelward.importers import parse_label_studio

LABELS = ["positive", "negative"]
ABSENT = object()


def task(task_id: int, project: object = ABSENT) -> dict[str, object]:
    record: dict[str, object] = {
        "id": task_id,
        "data": {"text": f"task {task_id} hello"},
        "annotations": [
            {
                "completed_by_name": "Sara",
                "result": [{"type": "choices", "value": {"choices": ["positive"]}}],
            }
        ],
    }
    if project is not ABSENT:
        record["project"] = project
    return record


class ProjectTypedTest(unittest.TestCase):
    def test_poisoned_project_rejected_by_record(self) -> None:
        content = json.dumps(
            [
                task(1, True),
                task(2, 2.5),
                task(3, ["p"]),
                task(4, "  "),
                task(5, "p\x0b"),
            ]
        )
        result = parse_label_studio(content, LABELS)
        # Hand count: 5 records read, 5 label entries; every record
        # rejected, so 0 items and 5 rejected annotations.
        self.assertEqual(result["records_read"], 5)
        self.assertEqual(result["items"], [])
        self.assertEqual(result["records_rejected"], 5)
        self.assertEqual(result["annotations_read"], 5)
        self.assertEqual(result["annotations_imported"], 0)
        self.assertEqual(result["annotations_rejected"], 5)
        joined = "\n".join(result["errors"])
        self.assertIn("project True", joined)
        self.assertIn("project 2.5", joined)
        self.assertIn("project ['p']", joined)
        self.assertIn("project is blank", joined)
        self.assertIn("U+000B", joined)

    def test_clean_project_imports_exactly(self) -> None:
        content = json.dumps(
            [
                task(1, 7),
                task(2, " proj\t"),
                task(3),
                task(4, None),
            ]
        )
        result = parse_label_studio(content, LABELS)
        # Hand count: 4 records, 4 items, 4 annotations imported.
        self.assertEqual(result["records_rejected"], 0)
        self.assertEqual(len(result["items"]), 4)
        self.assertEqual(result["annotations_imported"], 4)
        self.assertEqual(result["items"][0]["metadata"]["project"], 7)
        self.assertEqual(result["items"][1]["metadata"]["project"], " proj\t")
        self.assertNotIn("project", result["items"][2]["metadata"])
        self.assertNotIn("project", result["items"][3]["metadata"])

    def test_json_min_project_carried(self) -> None:
        content = json.dumps(
            [
                {
                    "id": 1,
                    "text": "hello",
                    "label": ["positive"],
                    "annotator": 5,
                    "project": 9,
                },
                {
                    "id": 2,
                    "text": "world",
                    "label": ["negative"],
                    "annotator": 5,
                    "project": ["p"],
                },
            ]
        )
        result = parse_label_studio(content, LABELS, annotator_map={"5": "Sara"})
        # Hand count: 2 records, first imports with project 9 in
        # metadata, second rejected naming its project.
        self.assertEqual(result["records_read"], 2)
        self.assertEqual(len(result["items"]), 1)
        self.assertEqual(result["records_rejected"], 1)
        self.assertEqual(result["items"][0]["metadata"]["project"], 9)
        self.assertIn("project ['p']", "\n".join(result["errors"]))


if __name__ == "__main__":
    unittest.main()
