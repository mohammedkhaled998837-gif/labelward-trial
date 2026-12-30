"""Imported annotator spellings are one labeler.

Hand expectation: Mona already on the roster; a CSV naming mona
and MONA imports both answers under the one existing Mona
(id 1), so the roster still holds exactly one labeler.
"""

import os
import tempfile
import unittest

from labelward.importers import parse_csv
from labelward.store import Store


class ImportLabelerIdentityReader3Test(unittest.TestCase):
    def test_case_spellings_credit_existing_labeler(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = Store(os.path.join(directory, "labelward.db"))
            store.add_labeler("Mona")
            result = parse_csv(
                "id,text,label,annotator\n1,hi,cat,mona\n2,yo,dog,MONA\n",
                ["cat", "dog"],
            )
            self.assertEqual(result["errors"], [])
            store.create_batch_from_import(
                "Batch", "classification", ["cat", "dog"], "csv", result
            )
            self.assertEqual(
                [(row["id"], row["name"]) for row in store.list_labelers()],
                [(1, "Mona")],
            )


if __name__ == "__main__":
    unittest.main()
