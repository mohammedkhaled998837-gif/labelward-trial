"""CSV image cells are read as written; nothing silently cleaned.

The image cell was stripped with Python whitespace (which includes
VT, FF and NEL), so an image name carrying a whitespace control
character around it imported as the clean name, an internal control
character was stored invisibly, and a control-only image cell read
as absent. The record is refused naming its line, the image column
and the U+XXXX code; clean, Arabic, space/tab-padded and blank
image cells keep importing.
"""

import unittest

from labelward.importers import parse_csv


class CsvImageCellTypedTest(unittest.TestCase):
    def test_control_character_image_cells_refused_named(self) -> None:
        result = parse_csv(
            "id,text,image\n"
            "A2749,one2749,\x0bcat2749.jpg\n"
            "B2749,two2749,dog2749.jpg\x0c\n"
            "C2749,three2749,bi\x01rd2749.jpg\n"
            "D2749,four2749,\x85\n",
            None,
        )
        self.assertEqual(result["items"], [])
        self.assertEqual(result["records_read"], 4)
        self.assertEqual(result["records_rejected"], 4)
        for line, code in (
            ("line 2", "U+000B"),
            ("line 3", "U+000C"),
            ("line 4", "U+0001"),
            ("line 5", "U+0085"),
        ):
            self.assertTrue(
                any(line in e and "image" in e and code in e for e in result["errors"]),
                (line, code, result["errors"]),
            )

    def test_clean_padded_arabic_and_blank_image_cells_still_import(self) -> None:
        result = parse_csv(
            "id,text,image\n"
            "A2749,one2749, cat2749.jpg \n"
            "B2749,two2749,\tقطة2749.jpg\t\n"
            "C2749,three2749,\n",
            None,
        )
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["records_read"], 3)
        self.assertEqual(result["records_rejected"], 0)
        self.assertEqual(
            [item["image"] for item in result["items"]],
            ["cat2749.jpg", "قطة2749.jpg", None],
        )


if __name__ == "__main__":
    unittest.main()
