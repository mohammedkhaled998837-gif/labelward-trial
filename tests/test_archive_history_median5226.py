"""Median archive decisions per actor beside the batch register.

Alpha5226 records 3 archive/restore decisions, Beta5226 records
1 and Gamma5226 records 2 in the same batch. Counts sorted
1/2/3, so the median is 2.00 beside Archive decisions 6, on the
printed register and every CSV row. Adding Delta5226 with 4
decisions makes counts 1/2/3/4 and the even median (2+3)/2 =
2.50 beside Archive decisions 10. A batch with no decision is
undefined, never 0, CSV header only.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.importers import parse_csv
from labelward.pages.archive_history_print import (
    median_archive_history_decisions_per_actor,
)
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def make_batch(day: HttpDay, name: str) -> int:
    result = parse_csv("id,text\nt-1,one\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = day.store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    return int(batch_id)


class ArchiveHistoryMedianTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.main = make_batch(self.day, "Archive history median main")
        self.empty = make_batch(self.day, "Archive history median empty")
        item = self.store.list_items(self.main)[0]
        self.store.exclude_item(item["id"], "duplicate", "QA5226")
        self.archived = False
        self.decision_number = 0

    def tearDown(self) -> None:
        self.day.close()

    def _decide(self, actor: str, count: int) -> None:
        for _ in range(count):
            self.decision_number += 1
            reason = f"decision {self.decision_number}"
            if self.archived:
                self.store.restore_batch(self.main, actor, reason)
            else:
                self.store.archive_batch(self.main, actor, reason)
            self.archived = not self.archived

    def _csv_rows(self, batch_id: int) -> list[list[str]]:
        status, raw = self.day.get(f"/batch/{batch_id}/archive-history.csv")
        self.assertEqual(status, 200)
        return list(csv.reader(io.StringIO(raw)))

    def test_empty_undefined(self) -> None:
        status, sheet = self.day.get(f"/batch/{self.empty}/archive-history/print")
        self.assertEqual(status, 200)
        self.assertIn("Archive decisions 0", sheet)
        self.assertIn("Median archive decisions per actor: undefined", sheet)
        self.assertEqual(
            self._csv_rows(self.empty),
            [
                [
                    "decision",
                    "detail",
                    "by",
                    "when",
                    "median_archive_history_decisions_per_actor",
                ]
            ],
        )

    def test_median_odd_then_even(self) -> None:
        # Archive/restore alternates: Alpha, Beta, Gamma, Alpha,
        # Gamma, Alpha gives Alpha 3, Beta 1 and Gamma 2.
        for actor in (
            "Alpha5226",
            "Beta5226",
            "Gamma5226",
            "Alpha5226",
            "Gamma5226",
            "Alpha5226",
        ):
            self._decide(actor, 1)

        status, sheet = self.day.get(f"/batch/{self.main}/archive-history/print")
        self.assertEqual(status, 200)
        self.assertIn("Archive decisions 6", sheet)
        self.assertIn("Median archive decisions per actor: 2.00", sheet)
        rows = self._csv_rows(self.main)
        self.assertEqual(rows[0][-1], "median_archive_history_decisions_per_actor")
        self.assertEqual([row[-1] for row in rows[1:]], ["2.00"] * 6)

        self._decide("Delta5226", 4)

        status, sheet = self.day.get(f"/batch/{self.main}/archive-history/print")
        self.assertEqual(status, 200)
        self.assertIn("Archive decisions 10", sheet)
        self.assertIn("Median archive decisions per actor: 2.50", sheet)
        rows = self._csv_rows(self.main)
        self.assertEqual([row[-1] for row in rows[1:]], ["2.50"] * 10)

    def test_unit_unrecorded_actor_outside(self) -> None:
        def entry(actor: str | None) -> dict[str, object]:
            return {"actor": actor}

        self.assertIsNone(median_archive_history_decisions_per_actor([]))
        self.assertIsNone(
            median_archive_history_decisions_per_actor([entry(None), entry("  ")])
        )
        self.assertEqual(
            median_archive_history_decisions_per_actor(
                [entry("Alpha5226"), entry("Alpha5226"), entry(None)]
            ),
            Fraction(2),
        )


if __name__ == "__main__":
    unittest.main()
