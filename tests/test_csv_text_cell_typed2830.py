"""CSV text cells are read as written; nothing stored invisibly.

Every mapped CSV cell refuses a control character by name except
the text cell: ESC/BEL/VT/FF/DEL in task text imported and was
stored invisibly, travelling into deliveries as text nobody wrote
cleanly. A control character other than tab/CR/LF refuses the
record naming its line, the text column, and the U+XXXX code.
NUL keeps its deliberate warning and is stored exactly; clean,
Arabic, tabbed, and quoted multi-line text imports exactly.
"""

import unittest

from labelward.importers import parse_csv

LABELS = ["up2830", "down2830"]
HEADER = "id,text,image,label,annotator\n"


class CsvTextCellTypedTest(unittest.TestCase):
    def test_poisoned_text_cells_refused_named(self) -> None:
        result = parse_csv(
            HEADER
            + "A2830,one\x1b2830,,up2830,Sara2830\n"
            + "B2830,two\x072830,,down2830,Omar2830\n"
            + "C2830,\x0bthree2830,,up2830,Sara2830\n"
            + "D2830,four2830\x0c,,down2830,Omar2830\n"
            + "E2830,five\x7f2830,,up2830,Sara2830\n",
            LABELS,
        )
        self.assertEqual(result["items"], [])
        self.assertEqual(result["records_read"], 5)
        self.assertEqual(result["records_rejected"], 5)
        self.assertEqual(result["annotations_read"], 5)
        self.assertEqual(result["annotations_imported"], 0)
        self.assertEqual(result["annotations_rejected"], 5)
        for line, code in (
            ("2", "U+001B"),
            ("3", "U+0007"),
            ("4", "U+000B"),
            ("5", "U+000C"),
            ("6", "U+007F"),
        ):
            self.assertTrue(
                any(
                    f"line {line}" in e and "text" in e and code in e
                    for e in result["errors"]
                ),
                result["errors"],
            )

    def test_clean_text_cells_import_exactly(self) -> None:
        result = parse_csv(
            HEADER
            + "A2830,نص2830,,up2830,Sara2830\n"
            + "B2830,with\ttab2830,,down2830,Omar2830\n"
            + 'C2830,"first2830\nsecond2830",,up2830,Sara2830\n'
            + "D2830,one\x002830,,down2830,Omar2830\n"
            + "E2830,,pic2830.png,up2830,Sara2830\n",
            LABELS,
        )
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["records_read"], 5)
        self.assertEqual(result["records_rejected"], 0)
        self.assertEqual(len(result["items"]), 5)
        self.assertEqual(result["annotations_imported"], 5)
        texts = [item["text"] for item in result["items"]]
        self.assertEqual(
            texts,
            [
                "نص2830",
                "with\ttab2830",
                "first2830\nsecond2830",
                "one\x002830",
                "",
            ],
        )
        nul = [w for w in result["warnings"] if "NUL" in w]
        self.assertEqual(len(nul), 1, result["warnings"])

    def test_mixed_poisoned_rejected_clean_imports(self) -> None:
        result = parse_csv(
            HEADER
            + "A2830,bad\x1b2830,,up2830,Sara2830\n"
            + "B2830,good2830,,down2830,Omar2830\n",
            LABELS,
        )
        self.assertEqual(result["records_read"], 2)
        self.assertEqual(result["records_rejected"], 1)
        self.assertEqual(len(result["items"]), 1)
        self.assertEqual(result["items"][0]["external_id"], "B2830")
        self.assertEqual(result["annotations_imported"], 1)
        self.assertEqual(result["annotations_rejected"], 1)


if __name__ == "__main__":
    unittest.main()
