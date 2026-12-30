"""All-events median counts a batch really named "not recorded".

Worked example: the batch named "not recorded" carries 2 events
(exclude, bring back), Alpha carries 1 (exclude). Counts per named
batch sorted 1/2, median (1+2)/2 = 1.50 on every CSV row. The
"not recorded" fallback is only for an event with no batch; it must
not swallow a real batch that carries that name.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class AllEventsBatchNamedNotRecordedReader3Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def _batch(self, name: str) -> int:
        result = parse_csv("id,text\nt-1,one\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        return batch_id

    def _item(self, batch_id: int) -> int:
        return int(self.store.list_items(batch_id)[0]["id"])

    def test_real_batch_named_not_recorded_counts_in_median(self) -> None:
        named = self._batch("not recorded")
        alpha = self._batch("Alpha")
        self.store.exclude_item(self._item(named), "duplicate", "Lead")
        self.store.unexclude_item(self._item(named), "Mona")
        self.store.exclude_item(self._item(alpha), "broken source", "Dana")

        status, raw = self.day.get("/all-events.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1 + 3)
        self.assertEqual(
            [r[0] for r in rows[1:]], ["Alpha", "not recorded", "not recorded"]
        )
        # Counts 2 and 1 by hand: median 1.50, not Alpha alone at 1.00.
        self.assertEqual([r[7] for r in rows[1:]], ["1.50"] * 3)


if __name__ == "__main__":
    unittest.main()
