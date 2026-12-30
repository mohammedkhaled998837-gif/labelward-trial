"""CSV metadata cells are read as written; nothing stored invisibly.

A column the lead did not map is copied into the item metadata
exactly as written and travels into deliveries, with no check: a
control character in such a cell was stored invisibly in metadata
nobody wrote cleanly, while every mapped cell already refuses one
by name. A control character except tab/CR/LF refuses the record
naming its line, the column, and the U+XXXX code; clean, Arabic,
space/tab-padded, blank, and multi-line values import exactly.
"""

import unittest

from labelward.importers import parse_csv

LABELS = ["up2763", "down2763"]
HEADER = "id,text,label,annotator,note\n"


class CsvMetadataCellTypedTest(unittest.TestCase):
    def test_poisoned_metadata_cells_refused_named(self) -> None:
        result = parse_csv(
            HEADER
            + "A2763,one2763,up2763,Sara2763,\x0bclean2763\n"
            + "B2763,two2763,down2763,Omar2763,clean2763\x0c\n"
            + "C2763,three2763,up2763,Sara2763,cle\x01an2763\n"
            + "D2763,four2763,down2763,Omar2763,\x85\n",
            LABELS,
        )
        self.assertEqual(result["items"], [])
        self.assertEqual(result["records_read"], 4)
        self.assertEqual(result["records_rejected"], 4)
        self.assertEqual(result["annotations_read"], 4)
        self.assertEqual(result["annotations_imported"], 0)
        self.assertEqual(result["annotations_rejected"], 4)
        for line, code in (
            ("2", "U+000B"),
            ("3", "U+000C"),
            ("4", "U+0001"),
            ("5", "U+0085"),
        ):
            self.assertTrue(
                any(
                    f"line {line}" in e and "note" in e and code in e
                    for e in result["errors"]
                ),
                result["errors"],
            )

    def test_clean_metadata_cells_import_exactly(self) -> None:
        result = parse_csv(
            HEADER
            + "A2763,one2763,up2763,Sara2763,  padded2763\t\n"
            + "B2763,two2763,down2763,Omar2763,ملحوظة2763\n"
            + "C2763,three2763,up2763,Sara2763,\n"
            + 'D2763,four2763,down2763,Omar2763,"first2763\nsecond2763"\n',
            LABELS,
        )
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["records_read"], 4)
        self.assertEqual(result["records_rejected"], 0)
        self.assertEqual(result["annotations_imported"], 4)
        notes = [item["metadata"]["note"] for item in result["items"]]
        self.assertEqual(
            notes,
            [
                "  padded2763\t",
                "ملحوظة2763",
                "",
                "first2763\nsecond2763",
            ],
        )


if __name__ == "__main__":
    unittest.main()
