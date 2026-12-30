"""A short CSV row is read as written; nothing imports truncated.

A row with fewer fields than the header (a truncated export line)
imported in silence: the missing trailing columns read as absent,
so the task landed unlabeled with no word that part of the file
never arrived, unlike an extra-fields row, refused by count. A
short row rejects naming its line and both field counts; a full
row with written-empty trailing cells imports as before, and a
blank line stays skipped.
"""

import unittest

from labelward.importers import parse_csv

LABELS = ["pos2861", "neg2861"]
HEADER = "id,text,label,annotator,note\n"


class CsvShortRowTest(unittest.TestCase):
    def test_short_rows_refused_named(self) -> None:
        result = parse_csv(
            HEADER
            + "S12861,hello2861\n"
            + "S22861,world2861,pos2861\n"
            + "S32861,again2861,pos2861,Sara2861\n",
            LABELS,
        )
        self.assertEqual(result["items"], [])
        self.assertEqual(result["records_read"], 3)
        self.assertEqual(result["records_rejected"], 3)
        self.assertEqual(result["annotations_read"], 2)
        self.assertEqual(result["annotations_imported"], 0)
        self.assertEqual(result["annotations_rejected"], 2)
        for line, fields in (("2", "2"), ("3", "3"), ("4", "4")):
            self.assertTrue(
                any(
                    f"line {line}" in e
                    and f"{fields} fields where the header has 5" in e
                    for e in result["errors"]
                ),
                result["errors"],
            )

    def test_full_rows_import_written_empty_and_blank_line(self) -> None:
        result = parse_csv(
            HEADER
            + "C12861,hello2861,pos2861,Sara2861,ok2861\n"
            + "\n"
            + "C22861,world2861,,,\n",
            LABELS,
        )
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["records_read"], 2)
        self.assertEqual(result["records_rejected"], 0)
        self.assertEqual(len(result["items"]), 2)
        self.assertEqual(result["annotations_imported"], 1)
        self.assertEqual(result["items"][1]["external_id"], "C22861")
        self.assertEqual(result["items"][1]["annotations"], [])

    def test_mixed_short_rejected_clean_imports(self) -> None:
        result = parse_csv(
            HEADER
            + "S12861,hello2861,pos2861\n"
            + "C12861,world2861,neg2861,Omar2861,ok2861\n",
            LABELS,
        )
        self.assertEqual(result["records_read"], 2)
        self.assertEqual(result["records_rejected"], 1)
        self.assertEqual(len(result["items"]), 1)
        self.assertEqual(result["items"][0]["external_id"], "C12861")
        self.assertEqual(result["annotations_imported"], 1)
        self.assertEqual(result["annotations_rejected"], 1)


if __name__ == "__main__":
    unittest.main()
