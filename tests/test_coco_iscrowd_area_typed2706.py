"""COCO iscrowd/area are read as written in the file.

``iscrowd`` used to be read by truthiness and stored unchecked, so
``"0"`` imported with a false crowd warning and ``2``/``true``
travelled into delivery; ``area`` was stored unchecked too, so a
string, boolean, or negative area imported silently. A present
``iscrowd`` must be the whole number 0 or 1 and a present ``area``
a finite number that is not negative; anything else rejects the
annotation naming the field and the typed value. Clean values and
absent fields import as before.
"""

import json
import unittest

from labelward.importers import parse_coco


def coco(annotations: list[dict[str, object]]) -> str:
    return json.dumps(
        {
            "images": [{"id": 1, "file_name": "cat.jpg", "width": 100, "height": 100}],
            "annotations": annotations,
            "categories": [{"id": 1, "name": "cat"}],
        }
    )


def ann(ann_id: int, bbox: list[float], **extra: object) -> dict[str, object]:
    return {
        "id": ann_id,
        "image_id": 1,
        "category_id": 1,
        "bbox": bbox,
        **extra,
    }


class CocoIscrowdAreaTypedTest(unittest.TestCase):
    def test_poisoned_iscrowd_and_area_rejected_named(self) -> None:
        # Hand-calculated: 6 annotations read, 0 imported, 6
        # rejected; each error names its field and typed value,
        # and the string "0" draws no crowd warning.
        result = parse_coco(
            coco(
                [
                    ann(1, [0, 0, 10, 10], iscrowd="0", area=100),
                    ann(2, [0, 0, 10, 10], iscrowd=2, area=100),
                    ann(3, [0, 0, 10, 10], iscrowd=True, area=100),
                    ann(4, [0, 0, 10, 10], iscrowd=0, area="100"),
                    ann(5, [0, 0, 10, 10], iscrowd=0, area=True),
                    ann(6, [0, 0, 10, 10], iscrowd=0, area=-5),
                ]
            ),
            existing_annotator="Sara2706",
        )
        errors = "\n".join(result["errors"])
        self.assertEqual(result["annotations_read"], 6)
        self.assertEqual(result["annotations_imported"], 0)
        self.assertEqual(result["annotations_rejected"], 6)
        self.assertIn("iscrowd '0'", errors)
        self.assertIn("iscrowd 2", errors)
        self.assertIn("iscrowd True", errors)
        self.assertIn("area '100'", errors)
        self.assertIn("area True", errors)
        self.assertIn("area -5", errors)
        self.assertNotIn("crowd annotation", "\n".join(result["warnings"]))

    def test_clean_and_absent_iscrowd_area_import(self) -> None:
        # Hand-calculated: 3 read, 3 imported, 0 rejected; the
        # iscrowd=1 box draws the crowd warning, extras carried;
        # absent fields default iscrowd 0 / area None.
        result = parse_coco(
            coco(
                [
                    ann(1, [0, 0, 10, 10], iscrowd=1, area=100),
                    ann(2, [20, 20, 5, 4], iscrowd=0, area=20),
                    ann(3, [30, 30, 2, 2]),
                ]
            ),
            existing_annotator="Sara2706",
        )
        self.assertEqual(result["annotations_read"], 3)
        self.assertEqual(result["annotations_imported"], 3)
        self.assertEqual(result["annotations_rejected"], 0)
        warnings = "\n".join(result["warnings"])
        self.assertIn("crowd annotation (iscrowd=1)", warnings)
        self.assertNotIn("does not equal", warnings)
        extras = [a["extra"] for a in result["items"][0]["annotations"]]
        self.assertEqual(
            [(e["iscrowd"], e["area"]) for e in extras],
            [(1, 100), (0, 20), (0, None)],
        )


if __name__ == "__main__":
    unittest.main()
