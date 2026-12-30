"""Annotation created_at/updated_at in a Label Studio file, read as written.

The export shape names ``created_at`` and ``updated_at`` on each
annotation. They used to be dropped in silence: a clean annotation
time never reached the batch, and a value that is not text at all
was not even read. A present value must be non-blank text without
control characters (except tab) and is carried exactly in the
annotation extra, refused by name otherwise; absent and null stay
absent, and no date format is invented.
"""

import json
import unittest

from labelward.importers import parse_label_studio

LABELS = ["positive", "negative"]


def ann(
    created_at: object = None,
    updated_at: object = None,
    name: str = "Sara",
) -> dict[str, object]:
    annotation: dict[str, object] = {
        "completed_by_name": name,
        "result": [{"type": "choices", "value": {"choices": ["positive"]}}],
    }
    if created_at is not None:
        annotation["created_at"] = created_at
    if updated_at is not None:
        annotation["updated_at"] = updated_at
    return annotation


def task(task_id: int, annotations: list[dict[str, object]]) -> dict[str, object]:
    return {
        "id": task_id,
        "data": {"text": f"task {task_id} hello world"},
        "annotations": annotations,
    }


class AnnotationTimestampsTest(unittest.TestCase):
    def test_poisoned_annotation_timestamps_rejected_by_record(self) -> None:
        content = json.dumps(
            [
                task(1, [ann(created_at=42)]),
                task(2, [ann(created_at=True)]),
                task(3, [ann(updated_at=["2027-01-01"])]),
                task(4, [ann(created_at="  ")]),
                task(5, [ann(updated_at="2027-01-01\x0b10:00")]),
            ]
        )
        result = parse_label_studio(content, LABELS)
        # Hand count: 5 records, 5 label entries read; every record
        # carries an annotation timestamp that is not clean text, so
        # every record is rejected by name and nothing imports.
        self.assertEqual(result["records_read"], 5)
        self.assertEqual(result["records_rejected"], 5)
        self.assertEqual(result["annotations_read"], 5)
        self.assertEqual(result["annotations_imported"], 0)
        self.assertEqual(result["annotations_rejected"], 5)
        self.assertEqual(result["items"], [])
        errors = "\n".join(result["errors"])
        for needle in (
            "record 1",
            "created_at 42",
            "record 2",
            "created_at True",
            "record 3",
            "updated_at ['2027-01-01']",
            "record 4",
            "created_at is blank",
            "record 5",
            "updated_at carries control character U+000B",
        ):
            self.assertIn(needle, errors)

    def test_clean_absent_and_null_timestamps_import_exactly(self) -> None:
        null_ann = ann(name="Layla")
        null_ann["created_at"] = None
        null_ann["updated_at"] = None
        content = json.dumps(
            [
                task(
                    1,
                    [
                        ann(
                            created_at="2027-01-01T10:00:00Z",
                            updated_at="2027-01-02T11:30:00Z",
                        )
                    ],
                ),
                task(2, [ann(created_at="2027-01-01\t10:00", name="Omar")]),
                task(3, [ann(name="Mona")]),
                task(4, [null_ann]),
            ]
        )
        result = parse_label_studio(content, LABELS)
        # Hand count: 4 records, 4 imported, 0 rejected; the stored
        # timestamps are exactly as written, absent and null stay None.
        self.assertEqual(result["records_read"], 4)
        self.assertEqual(result["records_rejected"], 0)
        self.assertEqual(result["annotations_imported"], 4)
        extras = [item["annotations"][0]["extra"] for item in result["items"]]
        self.assertEqual(
            [extra["annotation_created_at"] for extra in extras],
            ["2027-01-01T10:00:00Z", "2027-01-01\t10:00", None, None],
        )
        self.assertEqual(
            [extra["annotation_updated_at"] for extra in extras],
            ["2027-01-02T11:30:00Z", None, None, None],
        )

    def test_cancelled_annotation_timestamps_carried(self) -> None:
        cancelled = ann(
            created_at="2027-02-01T09:00:00Z",
            updated_at="2027-02-01T09:05:00Z",
            name="Omar",
        )
        cancelled["was_cancelled"] = True
        content = json.dumps([task(1, [ann(), cancelled])])
        result = parse_label_studio(content, LABELS)
        # Hand count: one label imported, one cancelled annotation
        # counted cancelled (never a label) with its times carried.
        self.assertEqual(result["records_rejected"], 0)
        self.assertEqual(result["annotations_imported"], 1)
        self.assertEqual(result["annotations_cancelled"], 1)
        kept = result["items"][0]["annotations"]
        self.assertTrue(kept[1]["cancelled"])
        self.assertEqual(
            kept[1]["extra"]["annotation_created_at"], "2027-02-01T09:00:00Z"
        )
        self.assertEqual(
            kept[1]["extra"]["annotation_updated_at"], "2027-02-01T09:05:00Z"
        )


if __name__ == "__main__":
    unittest.main()
