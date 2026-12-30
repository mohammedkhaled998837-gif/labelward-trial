"""Task updated_at arriving in a Label Studio file is read as written.

A record's updated_at used to be dropped in silence: unlike
created_at, which is checked and carried into item metadata, a
clean updated_at never reached metadata or delivery, and a blank,
control-carrying, or non-text one was not even read. A present
updated_at must be non-blank text without control characters
(except tab), refused by name otherwise; absent stays absent and
clean text imports exactly into metadata. No date format is
invented: the value is carried as text.
"""

import json
import unittest

from labelward.importers import parse_label_studio

LABELS = ["positive", "negative"]
ABSENT = object()


def task(task_id: int, updated_at: object = ABSENT) -> dict[str, object]:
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
    if updated_at is not ABSENT:
        record["updated_at"] = updated_at
    return record


class UpdatedAtTypedTest(unittest.TestCase):
    def test_poisoned_updated_at_rejected_by_record(self) -> None:
        content = json.dumps(
            [
                task(1, 42),
                task(2, True),
                task(3, ["2027-01-01"]),
                task(4, "  "),
                task(5, "2027-01-01\x0b"),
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
        self.assertIn("updated_at 42", joined)
        self.assertIn("updated_at True", joined)
        self.assertIn("updated_at ['2027-01-01']", joined)
        self.assertIn("updated_at is blank", joined)
        self.assertIn("U+000B", joined)

    def test_clean_updated_at_imports_exactly(self) -> None:
        content = json.dumps(
            [
                task(1, "2027-01-01T10:00:00Z"),
                task(2, " ٢٠٢٧-٠١-٠٢\t"),
                task(3),
                task(4, None),
            ]
        )
        result = parse_label_studio(content, LABELS)
        # Hand count: 4 records, 4 items, 4 annotations imported.
        self.assertEqual(result["records_rejected"], 0)
        self.assertEqual(len(result["items"]), 4)
        self.assertEqual(result["annotations_imported"], 4)
        self.assertEqual(
            result["items"][0]["metadata"]["updated_at"],
            "2027-01-01T10:00:00Z",
        )
        self.assertEqual(result["items"][1]["metadata"]["updated_at"], " ٢٠٢٧-٠١-٠٢\t")
        self.assertNotIn("updated_at", result["items"][2]["metadata"])
        self.assertNotIn("updated_at", result["items"][3]["metadata"])


if __name__ == "__main__":
    unittest.main()
