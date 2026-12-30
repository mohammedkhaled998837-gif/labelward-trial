"""COCO info/licenses sections are read as written.

The top-level ``info`` and ``licenses`` sections used to be
dropped in silence: a clean dataset description and license
list never reached the lead, a delivery writes its own info
and empty licenses, and a malformed section (info not an
object, licenses not a list of objects, a control character
in a name or value) was not even read. A malformed section
refuses the whole file naming the section and the typed value
or U+XXXX code, nothing imported; a clean non-empty section
imports as before and is named in one summary warning as set
aside; absent, null, and empty import with no warning.
"""

import json
import unittest

from labelward.importers import parse_coco


def coco(extra: dict[str, object]) -> str:
    payload: dict[str, object] = {
        "images": [{"id": 1, "file_name": "a.jpg"}],
        "annotations": [
            {"id": 1, "image_id": 1, "category_id": 1, "bbox": [0, 0, 10, 10]}
        ],
        "categories": [{"id": 1, "name": "cat"}],
    }
    payload.update(extra)
    return json.dumps(payload)


class CocoInfoLicensesTypedTest(unittest.TestCase):
    def test_poisoned_sections_refuse_whole_file_named(self) -> None:
        # Hand-calculated: each file has 1 image / 1 annotation /
        # 1 category, but a malformed top-level section refuses
        # the whole file: 0 items, 0 records read, 0 annotations
        # imported, one error naming the section and the typed
        # value or code, and no set-aside warning.
        cases: list[tuple[dict[str, object], str]] = [
            ({"info": "dataset"}, "info 'dataset'"),
            ({"info": {"description": "cats\x0b"}}, "info.description"),
            ({"licenses": {"id": 1}}, "licenses {'id': 1}"),
            ({"licenses": ["CC BY"]}, "licenses[1] 'CC BY'"),
            ({"licenses": [{"name": "CC\x0cBY"}]}, "licenses[1].name"),
        ]
        for extra, named in cases:
            with self.subTest(extra=extra):
                result = parse_coco(coco(extra), existing_annotator="Sara2811")
                errors = "\n".join(result["errors"])
                self.assertEqual(result["items"], [])
                self.assertEqual(result["records_read"], 0)
                self.assertEqual(result["annotations_imported"], 0)
                self.assertIn(named, errors)
                self.assertIn("nothing was imported", errors)
                self.assertEqual(
                    [w for w in result["warnings"] if "set aside" in w], []
                )
        vt = parse_coco(
            coco({"info": {"description": "cats\x0b"}}),
            existing_annotator="Sara2811",
        )
        self.assertIn("U+000B", "\n".join(vt["errors"]))
        ff = parse_coco(
            coco({"licenses": [{"name": "CC\x0cBY"}]}),
            existing_annotator="Sara2811",
        )
        self.assertIn("U+000C", "\n".join(ff["errors"]))

    def test_clean_sections_import_with_set_aside_warning(self) -> None:
        # Hand-calculated: clean non-empty info + 1 license ->
        # 1 item, 1 annotation imported, exactly one warning
        # naming info and 1 license set aside. Absent, null,
        # and empty sections -> same import, no warning.
        clean = parse_coco(
            coco(
                {
                    "info": {"description": "قطط\t2027", "version": "1.0"},
                    "licenses": [
                        {
                            "id": 1,
                            "name": "CC BY 4.0",
                            "url": "https://example.invalid/cc",
                        }
                    ],
                }
            ),
            existing_annotator="Sara2811",
        )
        self.assertEqual(len(clean["items"]), 1)
        self.assertEqual(clean["annotations_imported"], 1)
        self.assertEqual(clean["errors"], [])
        aside = [w for w in clean["warnings"] if "set aside" in w]
        self.assertEqual(len(aside), 1)
        self.assertIn("info", aside[0])
        self.assertIn("1 license", aside[0])
        empties: tuple[dict[str, object], ...] = (
            {},
            {"info": None, "licenses": None},
            {"info": {}, "licenses": []},
        )
        for extra in empties:
            with self.subTest(extra=extra):
                result = parse_coco(coco(extra), existing_annotator="Sara2811")
                self.assertEqual(len(result["items"]), 1)
                self.assertEqual(result["annotations_imported"], 1)
                self.assertEqual(
                    [w for w in result["warnings"] if "set aside" in w], []
                )


if __name__ == "__main__":
    unittest.main()
