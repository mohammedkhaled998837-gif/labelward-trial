"""Task metadata arriving in a Label Studio file is read as written.

Every data field besides the chosen text/image fields is copied
into the item metadata and travels into deliveries. It used to be
stored unchecked, so a control character in a metadata field name
or in a string value (top-level or nested) was stored invisibly.
A control character except tab/CR/LF refuses the record naming
the field and its U+XXXX code; clean values import exactly.
"""

import json
import unittest

from labelward.importers import parse_label_studio

LABELS = ["positive", "negative"]


def task(task_id: int, metadata: dict[str, object]) -> dict[str, object]:
    return {
        "id": task_id,
        "data": {"text": f"task {task_id} hello", **metadata},
        "annotations": [
            {
                "completed_by_name": "Sara",
                "result": [{"type": "choices", "value": {"choices": ["positive"]}}],
            }
        ],
    }


class TaskMetadataTypedTest(unittest.TestCase):
    def test_poisoned_metadata_rejected_by_record(self) -> None:
        content = json.dumps(
            [
                task(1, {"note": "clean\x0bnote"}),
                task(2, {"no\x0cte": "clean"}),
                task(3, {"tags": ["clean", "bad\x01tag"]}),
                task(4, {"origin": {"city": "bad\x85city"}}),
                task(5, {"origin": {"ci\x7fty": "clean"}}),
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
        self.assertIn("metadata field 'note'", joined)
        self.assertIn("U+000B", joined)
        self.assertIn("U+000C", joined)
        self.assertIn("metadata field 'tags'", joined)
        self.assertIn("U+0001", joined)
        self.assertIn("metadata field 'origin'", joined)
        self.assertIn("U+0085", joined)
        self.assertIn("U+007F", joined)

    def test_clean_metadata_imports_exactly(self) -> None:
        content = json.dumps(
            [
                task(1, {"note": "  padded\t"}),
                task(2, {"note": "ملحوظة", "blank": ""}),
                task(3, {"note": "first\nsecond\r\nthird"}),
                task(
                    4,
                    {
                        "count": 3,
                        "flag": True,
                        "tags": ["clean", "وسم"],
                        "origin": {"city": "القاهرة", "rank": 1.5},
                    },
                ),
            ]
        )
        result = parse_label_studio(content, LABELS)
        # Hand count: 4 records, 4 items, 4 annotations imported.
        self.assertEqual(result["records_rejected"], 0)
        self.assertEqual(len(result["items"]), 4)
        self.assertEqual(result["annotations_imported"], 4)
        self.assertEqual(result["items"][0]["metadata"], {"note": "  padded\t"})
        self.assertEqual(
            result["items"][1]["metadata"], {"note": "ملحوظة", "blank": ""}
        )
        self.assertEqual(
            result["items"][2]["metadata"], {"note": "first\nsecond\r\nthird"}
        )
        self.assertEqual(
            result["items"][3]["metadata"],
            {
                "count": 3,
                "flag": True,
                "tags": ["clean", "وسم"],
                "origin": {"city": "القاهرة", "rank": 1.5},
            },
        )


if __name__ == "__main__":
    unittest.main()
