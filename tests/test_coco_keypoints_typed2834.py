"""COCO annotation keypoints are read as written in the file.

A person-keypoints annotation carries ``keypoints`` ([x, y, v]
triples, v = 0 not labeled, 1 labeled not visible, 2 labeled
visible) and ``num_keypoints`` (how many are labeled, v > 0). Both
used to be dropped in silence: the box imported, the keypoints
never reached the lead, a COCO delivery writes no keypoints, and a
malformed value was not even read. A present keypoints that is not
x/y/v triples with finite x/y and whole v in 0/1/2, or a present
num_keypoints that is not a whole number not below 0 matching the
labeled count, rejects that annotation naming the field and the
typed value. Clean non-empty keypoints import the box as before
and are named in one summary warning as set aside, because the
batch stores boxes only. Absent, null, and empty import as before
with no warning.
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


class CocoKeypointsTypedTest(unittest.TestCase):
    def test_poisoned_keypoints_rejected_by_record(self) -> None:
        # Hand-calculated: all six annotations are rejected, so
        # 6 read / 0 imported / 6 rejected and no keypoints warning;
        # the image and the category still import.
        result = parse_coco(
            coco(
                [
                    ann(1, keypoints="nose"),
                    ann(2, keypoints=[1, 2]),
                    ann(3, keypoints=[1, 2, 3]),
                    ann(4, keypoints=[1, "2", 2]),
                    ann(5, keypoints=[1, 2, 2], num_keypoints="2"),
                    ann(6, keypoints=[1, 2, 2, 3, 4, 0], num_keypoints=2),
                ]
            ),
            existing_annotator="Sara",
        )
        self.assertEqual(result["annotations_read"], 6)
        self.assertEqual(result["annotations_imported"], 0)
        self.assertEqual(result["annotations_rejected"], 6)
        self.assertEqual(len(result["items"]), 1)
        self.assertEqual(result["labels_from_file"], ["person"])
        errors = "\n".join(result["errors"])
        for record in range(1, 7):
            self.assertIn(f"annotation record {record}", errors)
        self.assertIn("keypoints 'nose'", errors)
        self.assertIn("v=3", errors)
        self.assertIn("num_keypoints '2'", errors)
        self.assertIn("num_keypoints 2", errors)
        self.assertNotIn("keypoints", "\n".join(result["warnings"]).replace("num", ""))

    def test_clean_keypoints_named_set_aside_once(self) -> None:
        # Hand-calculated: A has 2 labeled of 3 triples (num=2
        # matches), B empty, C absent, D null: 4 imported, exactly
        # one warning naming 1 annotation's keypoints set aside.
        result = parse_coco(
            coco(
                [
                    ann(
                        1,
                        keypoints=[10, 10, 2, 20, 20, 1, 0, 0, 0],
                        num_keypoints=2,
                    ),
                    ann(2, keypoints=[], num_keypoints=0),
                    ann(3),
                    ann(4, keypoints=None, num_keypoints=None),
                ]
            ),
            existing_annotator="Sara",
        )
        self.assertEqual(result["annotations_read"], 4)
        self.assertEqual(result["annotations_imported"], 4)
        self.assertEqual(result["annotations_rejected"], 0)
        self.assertEqual(result["errors"], [])
        keypoint_warnings = [
            warning for warning in result["warnings"] if "keypoints" in warning
        ]
        self.assertEqual(len(keypoint_warnings), 1)
        self.assertIn("1 annotation", keypoint_warnings[0])
        self.assertIn("set aside", keypoint_warnings[0])


if __name__ == "__main__":
    unittest.main()
