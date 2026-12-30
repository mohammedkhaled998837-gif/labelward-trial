"""COCO segmentation is read as written in the file.

A present ``segmentation`` used to be stored and carried into
delivery unchecked, so a string, a polygon with a string, odd, or
too-few coordinates, and an RLE dict with negative counts or a
zero size all imported silently. Polygon form must be a list of
polygons of finite numbers in x/y pairs (at least 3 points); RLE
form must carry exactly ``counts`` (compressed string, or whole
numbers not negative) and ``size`` [height, width] positive whole
numbers. Anything else rejects the annotation naming the
segmentation fault. Absent, empty, and clean values import exact.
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


class CocoSegmentationTypedTest(unittest.TestCase):
    def test_poisoned_segmentation_rejected_named(self) -> None:
        # Hand-calculated: 6 annotations read, 0 imported, 6
        # rejected; each error names segmentation and its fault.
        result = parse_coco(
            coco(
                [
                    ann(1, [0, 0, 10, 10], segmentation="polygon"),
                    ann(
                        2,
                        [0, 0, 10, 10],
                        segmentation=[[0, 0, "10", 0, 10, 10]],
                    ),
                    ann(3, [0, 0, 10, 10], segmentation=[[0, 0, 10, 0, 10]]),
                    ann(4, [0, 0, 10, 10], segmentation=[[0, 0, 10, 10]]),
                    ann(
                        5,
                        [0, 0, 10, 10],
                        segmentation={"counts": [1, -2], "size": [10, 10]},
                    ),
                    ann(
                        6,
                        [0, 0, 10, 10],
                        segmentation={"counts": "abc", "size": [0, 10]},
                    ),
                ]
            ),
            existing_annotator="Sara2726",
        )
        errors = "\n".join(result["errors"])
        self.assertEqual(result["annotations_read"], 6)
        self.assertEqual(result["annotations_imported"], 0)
        self.assertEqual(result["annotations_rejected"], 6)
        self.assertIn("segmentation 'polygon'", errors)
        self.assertIn("segmentation polygon 1 coordinate '10'", errors)
        self.assertIn("segmentation polygon 1 has 5 coordinates", errors)
        self.assertIn("segmentation polygon 1 has 4 coordinates", errors)
        self.assertIn("segmentation counts -2", errors)
        self.assertIn("segmentation size [0, 10]", errors)

    def test_clean_and_absent_segmentation_import_exact(self) -> None:
        # Hand-calculated: 5 read, 5 imported, 0 rejected;
        # polygon, RLE counts list, RLE counts string, empty
        # list, and absent all carried exact.
        polygon = [[0, 0, 10, 0, 10, 10]]
        rle_list = {"counts": [90, 10], "size": [10, 10]}
        rle_string = {"counts": "aBc", "size": [10, 10]}
        result = parse_coco(
            coco(
                [
                    ann(1, [0, 0, 10, 10], segmentation=polygon),
                    ann(2, [20, 20, 5, 4], segmentation=rle_list, iscrowd=1),
                    ann(3, [30, 30, 2, 2], segmentation=rle_string, iscrowd=1),
                    ann(4, [40, 40, 2, 2], segmentation=[]),
                    ann(5, [50, 50, 2, 2]),
                ]
            ),
            existing_annotator="Sara2726",
        )
        self.assertEqual(result["annotations_read"], 5)
        self.assertEqual(result["annotations_imported"], 5)
        self.assertEqual(result["annotations_rejected"], 0)
        anns = result["items"][0]["annotations"]
        carried = [a["extra"]["segmentation"] for a in anns]
        self.assertEqual(carried, [polygon, rle_list, rle_string, [], None])


if __name__ == "__main__":
    unittest.main()
