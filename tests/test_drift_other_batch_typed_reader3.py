"""Drift's other-batch number is read as typed, like every record id.

Hand expectation: batch A and batch B, one task each, no finals.
Choosing B written as 5000 zeros then B's id is still B (leading
zeros are padding), so the drift report names B. Choosing 5000
nines refuses by name with the digit count, in a short message.
Choosing "+<B id>" refuses: a plus sign is a spelling nobody chose
for a record id, and int() silently reading it acts on B anyway.
"""

import unittest

from labelward.import_csv import parse_csv
from labelward.store_common import StoreError
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class DriftOtherBatchTypedReader3Test(unittest.TestCase):
    def test_other_batch_read_as_typed(self) -> None:
        day = HttpDay()
        self.addCleanup(day.close)
        store = day.store
        ids = []
        for name in ("drift-typed-a", "drift-typed-b"):
            result = parse_csv("id,text\nt-1,one\n", LABELS)
            self.assertFalse(result["errors"])
            batch_id, _ = store.create_batch_from_import(
                name, "classification", LABELS, "csv", result
            )
            assert isinstance(batch_id, int)
            ids.append(batch_id)
        batch_a, batch_b = ids

        report = store.label_drift(batch_a, "0" * 5000 + str(batch_b))
        self.assertEqual(report["batch_b"], "drift-typed-b")

        with self.assertRaises(StoreError) as caught:
            store.label_drift(batch_a, "9" * 5000)
        self.assertIn("5000", str(caught.exception))
        self.assertLess(len(str(caught.exception)), 200)

        with self.assertRaises(StoreError):
            store.label_drift(batch_a, f"+{batch_b}")


if __name__ == "__main__":
    unittest.main()
