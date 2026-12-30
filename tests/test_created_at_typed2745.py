"""Task created_at arriving in a Label Studio file is read as written.

A record's created_at is copied into the item metadata. It used to
be stored unchecked: a number, boolean, or list was stored as-is, a
control character inside it was stored invisibly, and a blank one
was silently dropped. A present created_at must be non-blank text
without control characters (except tab), refused by name otherwise;
absent stays absent and clean text imports exactly as written. No
date format is invented: the value is carried as text.
"""

import json
import unittest

from labelward.importers import parse_label_studio

LABELS = ["positive", "negative"]


def task(task_id: int, created_at: object = None) -> dict[str, object]:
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
    if created_at is not None:
        record["created_at"] = created_at
    return record


class CreatedAtTypedTest(unittest.TestCase):
    def test_poisoned_created_at_rejected_by_record(self) -> None:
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
        self.assertIn("created_at 42", joined)
        self.assertIn("created_at True", joined)
        self.assertIn("created_at ['2027-01-01']", joined)
        self.assertIn("created_at is blank", joined)
        self.assertIn("U+000B", joined)

    def test_clean_created_at_imports_exactly(self) -> None:
        content = json.dumps(
            [
                task(1, "2027-01-01T10:00:00Z"),
                task(2, " ٢٠٢٧-٠١-٠٢\t"),
                task(3),
            ]
        )
        result = parse_label_studio(content, LABELS)
        # Hand count: 3 records, 3 items, 3 annotations imported.
        self.assertEqual(result["records_rejected"], 0)
        self.assertEqual(len(result["items"]), 3)
        self.assertEqual(result["annotations_imported"], 3)
        self.assertEqual(
            result["items"][0]["metadata"]["created_at"],
            "2027-01-01T10:00:00Z",
        )
        self.assertEqual(result["items"][1]["metadata"]["created_at"], " ٢٠٢٧-٠١-٠٢\t")
        self.assertNotIn("created_at", result["items"][2]["metadata"])


if __name__ == "__main__":
    unittest.main()
