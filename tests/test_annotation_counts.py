"""Annotation counts must add up on every import path.

annotations_read == annotations_imported + annotations_rejected
                    + annotations_cancelled

A lead summing the report row must never find annotations that were
read but landed in no bucket (an all-wrong CSV once reported
annotations 2 / 0 / 0 / 0).
"""

import json
import unittest

from labelward.import_common import ImportResult
from labelward.importers import parse_coco, parse_csv, parse_label_studio

NAMES = {"1": "Sara", "2": "Omar"}


def assert_identity(case: unittest.TestCase, result: ImportResult) -> None:
    case.assertEqual(
        result["annotations_read"],
        result["annotations_imported"]
        + result["annotations_rejected"]
        + result["annotations_cancelled"],
        result,
    )


def counts(result: ImportResult) -> tuple[int, int, int, int]:
    return (
        result["annotations_read"],
        result["annotations_imported"],
        result["annotations_rejected"],
        result["annotations_cancelled"],
    )


class CsvAnnotationCountsTest(unittest.TestCase):
    def test_all_wrong_csv_counts_rejected_annotations(self) -> None:
        result = parse_csv(
            "id,text,label,annotator\n1,,pos,Sara\n2,hello,bogus,Omar\n",
            label_set=["pos", "neg"],
        )
        self.assertEqual(result["records_rejected"], 2)
        self.assertEqual(counts(result), (2, 0, 2, 0))
        assert_identity(self, result)

    def test_mixed_csv_counts_each_label_once(self) -> None:
        result = parse_csv(
            "id,text,label,annotator\n"
            "1,hello,pos,Sara\n"
            "2,world,bogus,Omar\n"
            "3,again,,Sara\n"
            "4,plain,,\n",
            label_set=["pos", "neg"],
        )
        # Line 4 has a labeler but no label: an error, no annotation read.
        self.assertEqual(counts(result), (2, 1, 1, 0))
        assert_identity(self, result)

    def test_duplicate_and_missing_id_rows_count_their_label(self) -> None:
        result = parse_csv(
            "id,text,label,annotator\n"
            "1,hello,pos,Sara\n"
            "1,again,pos,Omar\n"
            ",noid,neg,Sara\n",
            label_set=["pos", "neg"],
        )
        self.assertEqual(counts(result), (3, 1, 2, 0))
        assert_identity(self, result)


class LabelStudioAnnotationCountsTest(unittest.TestCase):
    def parse(
        self,
        annotations: list[dict[str, object]],
        task_type: str = "classification",
        data: dict[str, object] | None = None,
    ) -> ImportResult:
        content = json.dumps(
            [
                {
                    "id": 1,
                    "data": data or {"text": "hello"},
                    "annotations": annotations,
                }
            ]
        )
        return parse_label_studio(
            content, ["pos", "neg"], task_type, annotator_map=NAMES
        )

    def test_bad_label_and_cancelled_in_rejected_record(self) -> None:
        result = self.parse(
            [
                {
                    "completed_by": 1,
                    "result": [{"type": "choices", "value": {"choices": ["bogus"]}}],
                },
                {"completed_by": 2, "was_cancelled": True, "result": []},
            ]
        )
        self.assertEqual(counts(result), (2, 0, 1, 1))
        assert_identity(self, result)

    def test_duplicate_annotation_kept_once_counted_rejected(self) -> None:
        ann = {
            "completed_by": 1,
            "result": [{"type": "choices", "value": {"choices": ["pos"]}}],
        }
        result = self.parse([ann, dict(ann)])
        self.assertEqual(result["errors"], [])
        self.assertEqual(counts(result), (2, 1, 1, 0))
        assert_identity(self, result)

    def test_one_annotation_two_box_labels_counts_two_read(self) -> None:
        result = self.parse(
            [
                {
                    "completed_by": 1,
                    "result": [
                        {
                            "type": "rectanglelabels",
                            "value": {
                                "x": 1,
                                "y": 1,
                                "width": 10,
                                "height": 10,
                                "rectanglelabels": ["pos", "neg"],
                            },
                        }
                    ],
                }
            ],
            task_type="detection",
            data={"image": "a.jpg"},
        )
        self.assertEqual(result["errors"], [])
        self.assertEqual(counts(result), (2, 2, 0, 0))
        assert_identity(self, result)

    def test_conflicting_choices_count_two_rejected(self) -> None:
        result = self.parse(
            [
                {
                    "completed_by": 1,
                    "result": [
                        {"type": "choices", "value": {"choices": ["pos", "neg"]}}
                    ],
                },
            ]
        )
        self.assertEqual(counts(result), (2, 0, 2, 0))
        assert_identity(self, result)


class CocoAnnotationCountsTest(unittest.TestCase):
    def test_duplicate_annotation_kept_once_counted_rejected(self) -> None:
        content = json.dumps(
            {
                "images": [
                    {"id": 1, "file_name": "a.jpg", "width": 100, "height": 100}
                ],
                "categories": [{"id": 1, "name": "person"}],
                "annotations": [
                    {"id": 1, "image_id": 1, "category_id": 1, "bbox": [0, 0, 10, 10]},
                    {"id": 2, "image_id": 1, "category_id": 1, "bbox": [0, 0, 10, 10]},
                ],
            }
        )
        result = parse_coco(content, existing_annotator="Sara")
        self.assertEqual(counts(result), (2, 1, 1, 0))
        assert_identity(self, result)


if __name__ == "__main__":
    unittest.main()
