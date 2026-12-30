"""CSV header names are read as typed; nothing silently dropped.

A blank header name was skipped by the duplicate-header check and
every blank-named column landed under the same empty key, so a
second unnamed column silently replaced the first. A header name
with a whitespace control character around it was stripped to the
clean name. Both refuse the whole file by name, 0 imported;
space/tab padding around a real name keeps working.
"""

import unittest

from labelward.importers import parse_csv

LABELS = ["up2610", "down2610"]


class CsvHeaderTypedTest(unittest.TestCase):
    def test_two_blank_header_columns_refused_named(self) -> None:
        result = parse_csv(
            "id,text,,\nA2610,one2610,first2610,second2610\n"
            "B2610,two2610,third2610,fourth2610\n",
            LABELS,
        )
        self.assertEqual(result["items"], [])
        self.assertEqual(result["records_read"], 0)
        self.assertTrue(
            any(
                "blank" in e and "3" in e and "4" in e and "nothing was imported" in e
                for e in result["errors"]
            ),
            result["errors"],
        )

    def test_one_blank_header_column_refused_named(self) -> None:
        for header in ("id,text,", "id,text, ", "id,text,\t"):
            result = parse_csv(header + "\nA2610,one2610,extra2610\n", LABELS)
            self.assertEqual(result["items"], [], header)
            self.assertTrue(
                any(
                    "blank" in e and "3" in e and "nothing was imported" in e
                    for e in result["errors"]
                ),
                (header, result["errors"]),
            )

    def test_control_character_header_refused_named(self) -> None:
        cases = (
            ("\x0bid,text", "1", "U+000B"),
            ("id,te\x0cxt", "2", "U+000C"),
            ("id,text\x85", "2", "U+0085"),
            ("id,text,\x01note", "3", "U+0001"),
        )
        for header, column, code in cases:
            result = parse_csv(header + "\nA2610,one2610,x2610\n", LABELS)
            self.assertEqual(result["items"], [], header)
            self.assertTrue(
                any(
                    column in e and code in e and "nothing was imported" in e
                    for e in result["errors"]
                ),
                (header, result["errors"]),
            )

    def test_clean_and_padded_headers_still_import(self) -> None:
        clean = parse_csv(
            "id,text,label,annotator\n"
            "A2610,one2610,up2610,Nour2610\n"
            "B2610,two2610,down2610,Nour2610\n",
            LABELS,
        )
        self.assertEqual(clean["errors"], [])
        self.assertEqual([i["external_id"] for i in clean["items"]], ["A2610", "B2610"])
        padded = parse_csv(
            " id ,\ttext\t, label , annotator \n"
            "A2610,one2610,up2610,Nour2610\n"
            "B2610,two2610,down2610,Nour2610\n",
            LABELS,
        )
        self.assertEqual(padded["errors"], [])
        self.assertEqual(
            [i["external_id"] for i in padded["items"]], ["A2610", "B2610"]
        )
        self.assertEqual(padded["annotations_imported"], 2)


if __name__ == "__main__":
    unittest.main()
