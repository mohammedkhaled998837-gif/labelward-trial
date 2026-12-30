"""COCO image license/date_captured are read as written.

A present ``license`` used to be copied into item metadata
unchecked and carried into the COCO delivery export, so a
string/boolean/float/list license travelled as a license nobody
wrote. A present blank ``date_captured`` was silently skipped
while its blank value stayed in metadata. A present license
must be a whole JSON number and a present date_captured
non-blank text; anything else rejects the image record naming
the field and the typed value. Absent stays absent; clean
values import exactly.
"""

import json
import unittest

from labelward.importers import parse_coco


def coco(images: list[dict[str, object]]) -> str:
    return json.dumps(
        {
            "images": images,
            "annotations": [
                {
                    "id": index,
                    "image_id": image["id"],
                    "category_id": 1,
                    "bbox": [0, 0, 10, 10],
                }
                for index, image in enumerate(images, start=1)
            ],
            "categories": [{"id": 1, "name": "cat"}],
        }
    )


class CocoImageLicenseTypedTest(unittest.TestCase):
    def test_poisoned_license_and_blank_date_rejected_named(self) -> None:
        # Hand-calculated: 6 image records read, 0 items, 6 records
        # rejected; 6 annotations read, 0 imported, 6 rejected as
        # matching no imported image; each error names its field
        # and typed value (blank date named blank).
        result = parse_coco(
            coco(
                [
                    {"id": 1, "file_name": "a.jpg", "license": "3"},
                    {"id": 2, "file_name": "b.jpg", "license": True},
                    {"id": 3, "file_name": "c.jpg", "license": 1.5},
                    {"id": 4, "file_name": "d.jpg", "license": [3]},
                    {"id": 5, "file_name": "e.jpg", "date_captured": ""},
                    {"id": 6, "file_name": "f.jpg", "date_captured": " \t"},
                ]
            ),
            existing_annotator="Sara2753",
        )
        errors = "\n".join(result["errors"])
        self.assertEqual(result["records_read"], 6)
        self.assertEqual(result["items"], [])
        self.assertEqual(result["records_rejected"], 6)
        self.assertEqual(result["annotations_read"], 6)
        self.assertEqual(result["annotations_imported"], 0)
        self.assertEqual(result["annotations_rejected"], 6)
        self.assertIn("license '3'", errors)
        self.assertIn("license True", errors)
        self.assertIn("license 1.5", errors)
        self.assertIn("license [3]", errors)
        self.assertEqual(errors.count("date_captured is blank"), 2)

    def test_clean_license_and_date_import_exact(self) -> None:
        # Hand-calculated: 3 records read, 3 items, 0 rejected;
        # metadata license/date exactly 3/"2027-04-15 10:00:00"
        # with iso read, 0/absent, absent/absent; 3 annotations
        # imported.
        result = parse_coco(
            coco(
                [
                    {
                        "id": 1,
                        "file_name": "a.jpg",
                        "license": 3,
                        "date_captured": "2027-04-15 10:00:00",
                    },
                    {"id": 2, "file_name": "b.jpg", "license": 0},
                    {"id": 3, "file_name": "c.jpg"},
                ]
            ),
            existing_annotator="Sara2753",
        )
        self.assertEqual(result["records_read"], 3)
        self.assertEqual(result["records_rejected"], 0)
        self.assertEqual(len(result["items"]), 3)
        self.assertEqual(result["annotations_imported"], 3)
        first, second, third = (item["metadata"] for item in result["items"])
        self.assertEqual(first["license"], 3)
        self.assertEqual(first["date_captured"], "2027-04-15 10:00:00")
        self.assertEqual(first["date_captured_iso"], "2027-04-15")
        self.assertEqual(second["license"], 0)
        self.assertNotIn("date_captured", second)
        self.assertNotIn("license", third)
        self.assertNotIn("date_captured", third)


if __name__ == "__main__":
    unittest.main()
