"""CSV label cells are read as written; nothing silently dropped.

The label cell was stripped with Python whitespace (which includes
VT, FF and NEL) before validation, so a label carrying a whitespace
control character around it imported as the clean label, and a
control-only label cell read as empty so the annotation vanished
with no error. The record is refused naming its line, the label
column and the U+XXXX code; clean, Arabic and space/tab-padded
labels keep importing.
"""

import unittest

from labelward.importers import parse_csv

LABELS = ["up2634", "down2634"]


class CsvLabelCellTypedTest(unittest.TestCase):
    def test_control_character_label_cells_refused_named(self) -> None:
        result = parse_csv(
            "id,text,label,annotator\n"
            "A2634,one2634,\x0bup2634,Nour2634\n"
            "B2634,two2634,down2634\x85,Nour2634\n"
            "C2634,three2634,up\x012634,Nour2634\n"
            "D2634,four2634,\x0c,\n",
            LABELS,
        )
        self.assertEqual(result["items"], [])
        self.assertEqual(result["records_read"], 4)
        self.assertEqual(result["records_rejected"], 4)
        self.assertEqual(result["annotations_read"], 4)
        self.assertEqual(result["annotations_rejected"], 4)
        self.assertEqual(result["annotations_imported"], 0)
        for line, code in (
            ("line 2", "U+000B"),
            ("line 3", "U+0085"),
            ("line 4", "U+0001"),
            ("line 5", "U+000C"),
        ):
            self.assertTrue(
                any(line in e and "label" in e and code in e for e in result["errors"]),
                (line, code, result["errors"]),
            )

    def test_clean_padded_and_empty_label_cells_still_import(self) -> None:
        result = parse_csv(
            "id,text,label,annotator\n"
            "A2634,one2634, up2634 ,Nour2634\n"
            "B2634,two2634,\tdown2634\t,Nour2634\n"
            "C2634,three2634,,\n",
            LABELS,
        )
        self.assertEqual(result["errors"], [])
        self.assertEqual(
            [i["external_id"] for i in result["items"]],
            ["A2634", "B2634", "C2634"],
        )
        self.assertEqual(result["annotations_imported"], 2)
        self.assertEqual(result["items"][2]["annotations"], [])


if __name__ == "__main__":
    unittest.main()
