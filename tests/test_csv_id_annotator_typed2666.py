"""CSV id/annotator cells are read as written; nothing silently trimmed.

The id cell went through canonicalisation (Python-whitespace split)
and the annotator cell through strip(), so a whitespace control
character around an id or a labeler name vanished and the clean
value imported, an internal control character was stored invisibly,
and a control-only annotator cell beside a label read as absent and
the annotation was credited to the fallback labeler. Each refuses
the record naming its line, the column, and the U+XXXX code;
space/tab padding and Arabic import as before.
"""

import unittest

from labelward.importers import parse_csv

LABELS = ["up2666", "down2666"]
HEADER = "id,text,label,annotator\n"


class CsvIdAnnotatorTypedTest(unittest.TestCase):
    def test_poisoned_id_and_annotator_cells_refused_named(self) -> None:
        result = parse_csv(
            HEADER
            + "\x0bA2666,one2666,,\n"
            + "B\x012666,two2666,,\n"
            + "C2666,three2666,up2666,\x0cSara2666\n"
            + "D2666,four2666,down2666,Omar2666\x85\n"
            + "E2666,five2666,up2666,\x0b\n",
            LABELS,
            existing_annotator="Fallback2666",
        )
        self.assertEqual(result["items"], [])
        self.assertEqual(result["records_read"], 5)
        self.assertEqual(result["records_rejected"], 5)
        self.assertEqual(result["annotations_read"], 3)
        self.assertEqual(result["annotations_imported"], 0)
        self.assertEqual(result["annotations_rejected"], 3)
        for line, column, code in (
            ("2", "id", "U+000B"),
            ("3", "id", "U+0001"),
            ("4", "annotator", "U+000C"),
            ("5", "annotator", "U+0085"),
            ("6", "annotator", "U+000B"),
        ):
            self.assertTrue(
                any(
                    f"line {line}" in e and column in e and code in e
                    for e in result["errors"]
                ),
                (line, column, code, result["errors"]),
            )

    def test_padded_and_arabic_cells_import_clean(self) -> None:
        result = parse_csv(
            HEADER
            + " A2666 ,one2666,up2666,\tSara2666\t\n"
            + "مهمة2666,نص2666,down2666,سارة2666\n",
            LABELS,
        )
        self.assertEqual(result["errors"], [])
        self.assertEqual(
            [item["external_id"] for item in result["items"]],
            ["A2666", "مهمة2666"],
        )
        self.assertEqual(result["annotations_imported"], 2)
        self.assertEqual(
            [item["annotations"][0]["annotator"] for item in result["items"]],
            ["Sara2666", "سارة2666"],
        )


if __name__ == "__main__":
    unittest.main()
