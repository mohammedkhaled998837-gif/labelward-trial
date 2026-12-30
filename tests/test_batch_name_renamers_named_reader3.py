"""Renamers count only named renamers, as the median does.

Worked example: three renames -- one with no recorded renamer,
one by " Mona ", one by "Mona" -- are Renames 3 by Renamers 1,
and the median renames per renamer is 2 / 1 = 2.00 (the unnamed
rename stays outside the median). The unnamed
rename must not invent a renamer called "not recorded", and the
two spellings of Mona are the one renamer the median counts.
"""

import unittest

from labelward.importers import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class BatchNameRenamersNamedReader3Test(unittest.TestCase):
    def test_unnamed_rename_invents_no_renamer(self) -> None:
        day = HttpDay()
        try:
            result = parse_csv("id,text\nt-1,one\n", LABELS)
            self.assertEqual(result["errors"], [])
            batch_id, _ = day.store.create_batch_from_import(
                "Names reader3 start", "classification", LABELS, "csv", result
            )
            day.store.rename_batch(batch_id, "Names reader3 two", None)
            day.store.rename_batch(batch_id, "Names reader3 three", " Mona ")
            day.store.rename_batch(batch_id, "Names reader3 final", "Mona")

            status, sheet = day.get(f"/batch/{batch_id}/name-history/print")
            self.assertEqual(status, 200)
            self.assertIn("Renames 3", sheet)
            self.assertIn("Renamers 1", sheet)
            self.assertIn("Median renames per renamer: 2.00", sheet)
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
