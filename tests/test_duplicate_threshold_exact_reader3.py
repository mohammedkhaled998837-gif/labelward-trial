"""The typed duplicate threshold survives screen, CSV, print.

Hand calculation: task A has 10 shared + 35 own words, task
B has the 10 shared + 36 own words, so similarity is
10/81 = 0.12345679... . A threshold typed 0.1234567 is below
that, so the pair is listed, and the CSV carries the typed
threshold 0.1234567, not a rounded 0.123457 (which is above
10/81 and would drop the pair from the download).
"""

import unittest
from typing import cast

from labelward.duplicates import duplicate_report, duplicates_csv
from labelward.store_batches_types import ItemRow


def item(item_id: int, external_id: str, text: str) -> ItemRow:
    return cast(
        ItemRow,
        {"id": item_id, "external_id": external_id, "text": text},
    )


class DuplicateThresholdExactReader3Test(unittest.TestCase):
    def test_typed_threshold_is_carried_exactly(self) -> None:
        shared = [f"shared{i}" for i in range(10)]
        items = [
            item(1, "A", " ".join(shared + [f"a{i}" for i in range(35)])),
            item(2, "B", " ".join(shared + [f"b{i}" for i in range(36)])),
        ]
        report = duplicate_report(items, "0.1234567")
        self.assertEqual(len(report["pairs"]), 1)
        self.assertEqual(report["pairs"][0]["shared_words"], 10)
        self.assertEqual(report["pairs"][0]["union_words"], 81)
        self.assertIn("0.1234567,A,B,", duplicates_csv(report))


if __name__ == "__main__":
    unittest.main()
