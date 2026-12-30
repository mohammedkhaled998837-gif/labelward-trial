"""Median archive decisions per batch beside the register.

Hand-calculated first: Alpha4942 archived/restored/archived (3
decisions), Beta4942 archived (1), Gamma4942 archived/restored
(2). Counts sorted 1/2/3, so the median is 2.00 beside
Decisions 6 on the batch archive screen, the printable register
and every CSV row. Adding Delta4942 with 4 decisions makes the
counts 1/2/3/4 and the even median (2+3)/2 = 2.50. A batch with
no recorded decision is not in the register and is not invented
as a zero; with no decision at all the median is undefined,
never 0, and the CSV is the header only. Per actor: Lead4942 2,
Mona4942 2, Karim4942 1, Dana4942 1, counts sorted 1/1/2/2, so
the per-actor median is 1.50; after Delta4942 the counts are
Lead4942 3, Mona4942 4, Karim4942 2, Dana4942 1, sorted
1/2/3/4, median 2.50.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from labelward.pages.all_batch_archive_decisions_print import (
    median_decisions_per_batch,
    median_decisions_per_batch_text,
)
from labelward.store import Store
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def make_finished_batch(store: Store, name: str) -> int:
    result = parse_csv("id,text\nt-1,one\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    item = store.list_items(int(batch_id))[0]
    store.exclude_item(item["id"], "out of scope", "Setup4942")
    return int(batch_id)


class ArchiveMedianDecisions4942Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def test_median_beside_register(self) -> None:
        alpha = make_finished_batch(self.store, "Alpha4942")
        status, sheet = self.day.get("/batch-archive-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Median decisions per batch: undefined", sheet)
        status, page = self.day.get(f"/batch/{alpha}/archive")
        self.assertEqual(status, 200)
        self.assertIn("Median decisions per batch: undefined", page)
        status, raw = self.day.get("/batch-archive-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows,
            [
                [
                    "batch",
                    "decision",
                    "detail",
                    "by",
                    "when",
                    "median_decisions_per_batch",
                    "median_all_archive_decisions_per_actor",
                ]
            ],
        )

        beta = make_finished_batch(self.store, "Beta4942")
        gamma = make_finished_batch(self.store, "Gamma4942")
        make_finished_batch(self.store, "Quiet4942")
        self.store.archive_batch(alpha, "Lead4942", "delivered")
        self.store.restore_batch(alpha, "Mona4942", "follow-up")
        self.store.archive_batch(alpha, "Karim4942", "closed")
        self.store.archive_batch(beta, "Dana4942", "done")
        self.store.archive_batch(gamma, "Lead4942", "delivered")
        self.store.restore_batch(gamma, "Mona4942", "follow-up")

        status, sheet = self.day.get("/batch-archive-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 6", sheet)
        self.assertIn("Median decisions per batch: 2.00", sheet)
        self.assertIn("Median archive decisions per actor across batches: 1.50", sheet)
        status, page = self.day.get(f"/batch/{alpha}/archive")
        self.assertEqual(status, 200)
        self.assertIn("Median decisions per batch: 2.00", page)
        status, raw = self.day.get("/batch-archive-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 7)
        self.assertEqual(
            rows[0][-2:],
            ["median_decisions_per_batch", "median_all_archive_decisions_per_actor"],
        )
        self.assertEqual([row[-2] for row in rows[1:]], ["2.00"] * 6)
        self.assertEqual([row[-1] for row in rows[1:]], ["1.50"] * 6)

        delta = make_finished_batch(self.store, "Delta4942")
        self.store.archive_batch(delta, "Lead4942", "delivered")
        self.store.restore_batch(delta, "Mona4942", "follow-up")
        self.store.archive_batch(delta, "Karim4942", "closed")
        self.store.restore_batch(delta, "Mona4942", "follow-up again")
        status, sheet = self.day.get("/batch-archive-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 10", sheet)
        self.assertIn("Median decisions per batch: 2.50", sheet)
        self.assertIn("Median archive decisions per actor across batches: 2.50", sheet)
        status, raw = self.day.get("/batch-archive-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual([row[-2] for row in rows[1:]], ["2.50"] * 10)
        self.assertEqual([row[-1] for row in rows[1:]], ["2.50"] * 10)

    def test_median_unit(self) -> None:
        self.assertIsNone(median_decisions_per_batch([]))
        self.assertEqual(median_decisions_per_batch_text([]), "undefined")


if __name__ == "__main__":
    unittest.main()
