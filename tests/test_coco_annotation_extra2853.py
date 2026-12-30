"""COCO annotation extra fields are read as written in the file.

Fields beyond the ones the batch stores (id, image_id, category_id,
bbox, iscrowd, area, segmentation, keypoints, num_keypoints) used
to be dropped in silence: the box imported, the extra values never
reached the lead, a COCO delivery writes none of them, and a
control character inside one was not even read. A control
character (except tab or a line break) in an extra field name or
string value, nested included, rejects that annotation naming the
field path and its U+XXXX code. Clean extra fields import the box
as before and are named in one summary warning as set aside.
"""

import json
import unittest

from labelward.importers import parse_coco


def coco(annotations: list[dict[str, object]]) -> str:
    return json.dumps(
        {
            "images": [{"id": 1, "file_name": "a.jpg", "width": 100, "height": 100}],
            "annotations": annotations,
            "categories": [{"id": 1, "name": "person"}],
        }
    )


def ann(index: int, **extra: object) -> dict[str, object]:
    base: dict[str, object] = {
        "id": index,
        "image_id": 1,
        "category_id": 1,
        "bbox": [index, index, 10, 10],
    }
    base.update(extra)
    return base


class CocoAnnotationExtraTest(unittest.TestCase):
    def test_poisoned_extra_rejected_by_record(self) -> None:
        # Hand-calculated: all three annotations are rejected, so
        # 3 read / 0 imported / 3 rejected and no set-aside warning.
        result = parse_coco(
            coco(
                [
                    ann(1, note="bad\x1bnote"),
                    ann(2, tags=["ok", "bad\x7f"]),
                    ann(3, **{"sco\x0bre": 0.9}),
                ]
            ),
            existing_annotator="Sara",
        )
        self.assertEqual(result["annotations_read"], 3)
        self.assertEqual(result["annotations_imported"], 0)
        self.assertEqual(result["annotations_rejected"], 3)
        errors = "\n".join(result["errors"])
        self.assertIn("annotation record 1", errors)
        self.assertIn("note", errors)
        self.assertIn("U+001B", errors)
        self.assertIn("tags[2]", errors)
        self.assertIn("U+007F", errors)
        self.assertIn("U+000B", errors)
        self.assertFalse(any("set aside" in warning for warning in result["warnings"]))

    def test_clean_extra_imports_named_set_aside(self) -> None:
        # Hand-calculated: 3 imported; two carry extra fields, so
        # exactly one warning naming 2 annotation(s) set aside.
        result = parse_coco(
            coco(
                [
                    ann(1, note="مراجعة\tأولى\nسطر", score=0.9),
                    ann(2),
                    ann(3, review={"by": "lead", "flags": ["", "ok"]}),
                ]
            ),
            existing_annotator="Sara",
        )
        self.assertEqual(result["annotations_read"], 3)
        self.assertEqual(result["annotations_imported"], 3)
        self.assertEqual(result["annotations_rejected"], 0)
        aside = [w for w in result["warnings"] if "set aside" in w]
        self.assertEqual(len(aside), 1)
        self.assertIn("2 annotation(s)", aside[0])


if __name__ == "__main__":
    unittest.main()
