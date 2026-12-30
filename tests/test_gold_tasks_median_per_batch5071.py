"""Median gold tasks per batch beside the across-batches register.

Hand-calculated first: Alpha5071 carries 3 gold tasks, Beta5071
1, Gamma5071 2, and Quiet5071 none, so Quiet5071 stays outside
the median rather than being invented as a zero. Counts sorted
1/2/3 give median 2.00 beside Gold tasks 6, on the printed
register and every CSV row. Adding Delta5071 with 4 gold tasks
makes counts 1/2/3/4, median (2+3)/2 = 2.50 beside Gold tasks
10. Empty register: median undefined, CSV header only with the
new column last. The median is the middle count, or the mean of
the two middle counts for an even batch count, each named batch
weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); no typical
gold-task count is imposed.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.importers import parse_csv
from labelward.pages.all_gold_tasks_print import median_gold_tasks_per_batch
from labelward.store import Store
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def make_batch(store: Store, name: str) -> int:
    result = parse_csv("id,text\nt-1,one\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    assert batch_id is not None
    return int(batch_id)


def add_gold(store: Store, batch_id: int, prefix: str, count: int) -> None:
    for index in range(1, count + 1):
        store.add_gold_task(
            batch_id,
            f"{prefix}{index}",
            f"gold {prefix}{index}",
            "positive",
            "QA lead",
        )


class GoldTasksMedianPerBatch5071Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def test_median_beside_register_and_csv(self) -> None:
        day = self.day
        status, sheet = day.get("/all-gold-tasks/print")
        self.assertEqual(status, 200)
        self.assertIn("Median gold tasks per batch: undefined", sheet)
        status, raw = day.get("/all-gold-tasks.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][-2], "median_gold_tasks_per_batch")
        self.assertEqual(rows[0][-1], "median_all_answered_per_gold_task")

        alpha = make_batch(self.store, "Alpha5071")
        beta = make_batch(self.store, "Beta5071")
        gamma = make_batch(self.store, "Gamma5071")
        make_batch(self.store, "Quiet5071")
        add_gold(self.store, alpha, "A", 3)
        add_gold(self.store, beta, "B", 1)
        add_gold(self.store, gamma, "G", 2)

        status, sheet = day.get("/all-gold-tasks/print")
        self.assertEqual(status, 200)
        self.assertIn("Gold tasks 6", sheet)
        self.assertIn("Median gold tasks per batch: 2.00", sheet)
        self.assertNotIn("Quiet5071", sheet)
        status, raw = day.get("/all-gold-tasks.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(rows[0][-2], "median_gold_tasks_per_batch")
        self.assertEqual(rows[0][-1], "median_all_answered_per_gold_task")
        self.assertEqual(len(rows), 1 + 6)
        self.assertEqual([r[-2] for r in rows[1:]], ["2.00"] * 6)
        self.assertEqual([r[-1] for r in rows[1:]], ["0.00"] * 6)

        delta = make_batch(self.store, "Delta5071")
        add_gold(self.store, delta, "D", 4)
        status, sheet = day.get("/all-gold-tasks/print")
        self.assertEqual(status, 200)
        self.assertIn("Gold tasks 10", sheet)
        self.assertIn("Median gold tasks per batch: 2.50", sheet)
        status, raw = day.get("/all-gold-tasks.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1 + 10)
        self.assertEqual([r[-2] for r in rows[1:]], ["2.50"] * 10)
        self.assertEqual([r[-1] for r in rows[1:]], ["0.00"] * 10)

    def test_median_unit_counts(self) -> None:
        self.assertIsNone(median_gold_tasks_per_batch([]))
        self.assertEqual(
            median_gold_tasks_per_batch([("Alpha", 3), ("Beta", 1), ("Gamma", 2)]),
            Fraction(2),
        )
        self.assertEqual(
            median_gold_tasks_per_batch(
                [("Alpha", 3), ("Beta", 1), ("Gamma", 2), ("Delta", 4)]
            ),
            Fraction(5, 2),
        )


if __name__ == "__main__":
    unittest.main()
