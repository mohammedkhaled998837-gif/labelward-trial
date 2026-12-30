"""Median compared tasks per labeler pair in month pooled agreement.

Hand-calculated first: three classification batches sharing one
label set in the chosen period. Alpha5388 with Beta5388 compared
3 tasks, Alpha5388 with Gamma5388 compared 1, and Beta5388 with
Gamma5388 compared 2, so the pair compared counts are 3/1/2,
sorted 1/2/3, and the median is 2.00 beside Pairs 3 on the
printable month pooled sheet and every CSV row, for the original
answers and the current answers alike (no rework). Adding
Delta5388 compared with Alpha5388 on 4 tasks makes the counts
1/2/3/4, so the even median is (2+3)/2 = 2.50 beside Pairs 4.
A period with no pair is undefined, never 0, and its original
and current CSV summary rows carry undefined in the new last
column.
"""

import csv
import io
import unittest
from fractions import Fraction
from typing import cast

from labelward.importers import parse_csv
from labelward.pages.month_pooled_print import (
    median_month_pooled_compared_per_pair,
)
from labelward.store import Store
from labelward.store_quality_agreement import PairwiseRow
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]
PERIOD = "start=2000-01-01&end=2100-01-01"


def pair_row5388(compared: int) -> PairwiseRow:
    return cast(PairwiseRow, {"compared": compared})


def compared_batch5388(
    store: Store, name: str, tasks: int, labeler_ids: list[int]
) -> None:
    text = "id,text\n" + "".join(f"{name}-{n},task {n}\n" for n in range(1, tasks + 1))
    result = parse_csv(text, LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    assert batch_id is not None
    store.assign_batch(batch_id, labeler_ids, tasks)
    for labeler_id in labeler_ids:
        for assignment in store.assignments_for_labeler(labeler_id):
            if assignment["batch_id"] == batch_id:
                store.submit(
                    assignment["id"],
                    [{"label": "positive", "bbox": None, "coord": None}],
                )


class MonthPooledMedianCompared5388Test(unittest.TestCase):
    def test_median_compared_per_pair(self) -> None:
        day = HttpDay()
        try:
            store = day.store
            ids = {}
            for name in ("Alpha5388", "Beta5388", "Gamma5388"):
                labeler, _ = store.add_labeler(name)
                ids[name] = labeler["id"]
            compared_batch5388(store, "AB5388", 3, [ids["Alpha5388"], ids["Beta5388"]])
            compared_batch5388(store, "AC5388", 1, [ids["Alpha5388"], ids["Gamma5388"]])
            compared_batch5388(store, "BC5388", 2, [ids["Beta5388"], ids["Gamma5388"]])

            status, sheet = day.get(f"/month/pooled/print?{PERIOD}")
            self.assertEqual(status, 200)
            self.assertIn("Pairs 3", sheet)
            self.assertIn(
                "Median compared tasks per pair (original answers): 2.00",
                sheet,
            )
            self.assertIn(
                "Median compared tasks per pair (current answers): 2.00",
                sheet,
            )
            status, raw = day.get(f"/month/pooled.csv?{PERIOD}")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(rows[0][-1], "median_month_pooled_compared_per_pair")
            self.assertEqual(len(rows), 7)
            for row in rows[1:]:
                self.assertEqual(row[-1], "2.00", row)
            compared = {(row[2], row[rows[0].index("compared")]) for row in rows[1:]}
            self.assertEqual(
                compared,
                {
                    (answers, count)
                    for answers in ("original", "current")
                    for count in ("1", "2", "3")
                },
            )

            delta, _ = store.add_labeler("Delta5388")
            compared_batch5388(store, "AD5388", 4, [ids["Alpha5388"], delta["id"]])
            status, sheet = day.get(f"/month/pooled/print?{PERIOD}")
            self.assertEqual(status, 200)
            self.assertIn("Pairs 4", sheet)
            self.assertIn(
                "Median compared tasks per pair (original answers): 2.50",
                sheet,
            )
            self.assertIn(
                "Median compared tasks per pair (current answers): 2.50",
                sheet,
            )
            status, raw = day.get(f"/month/pooled.csv?{PERIOD}")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(len(rows), 9)
            for row in rows[1:]:
                self.assertEqual(row[-1], "2.50", row)

            empty = "start=1990-01-01&end=1990-12-31"
            status, sheet = day.get(f"/month/pooled/print?{empty}")
            self.assertEqual(status, 200)
            self.assertIn("Pairs 0", sheet)
            self.assertIn(
                "Median compared tasks per pair (original answers): undefined",
                sheet,
            )
            self.assertIn(
                "Median compared tasks per pair (current answers): undefined",
                sheet,
            )
            status, raw = day.get(f"/month/pooled.csv?{empty}")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(rows[0][-1], "median_month_pooled_compared_per_pair")
            self.assertEqual(len(rows), 3)
            for row in rows[1:]:
                self.assertEqual(row[-1], "undefined", row)
        finally:
            day.close()

    def test_median_unit_counts(self) -> None:
        self.assertEqual(
            median_month_pooled_compared_per_pair(
                [
                    pair_row5388(7),
                    pair_row5388(1),
                    pair_row5388(7),
                    pair_row5388(12),
                ]
            ),
            Fraction(7),
        )
        self.assertEqual(
            median_month_pooled_compared_per_pair(
                [pair_row5388(2), pair_row5388(9), pair_row5388(4)]
            ),
            Fraction(4),
        )
        self.assertEqual(
            median_month_pooled_compared_per_pair([pair_row5388(3), pair_row5388(4)]),
            Fraction(7, 2),
        )
        self.assertEqual(
            median_month_pooled_compared_per_pair([pair_row5388(5)]),
            Fraction(5),
        )
        self.assertIsNone(median_month_pooled_compared_per_pair([]))


if __name__ == "__main__":
    unittest.main()
