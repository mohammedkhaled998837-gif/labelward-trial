"""Median backup decisions per named actor beside the register.

Worked example first: Alpha5059 creates three backups, Gamma5059
creates two, and Beta5059 restores one, so the named-actor counts
are 3, 2, and 1; sorted 1/2/3, the median is 2.00 beside
Decisions 6. Delta5059 then creates four, making the counts
4, 3, 2, and 1; sorted 1/2/3/4, the even median is
(2 + 3) / 2 = 2.50 beside Decisions 10. Before any decision the
median is undefined and the CSV is header only. A decision with
no recorded actor stays outside the median rather than being
invented as a named actor or a zero.
"""

import csv
import io
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

from labelward.pages.backup_decisions_print import (
    median_backup_decisions_per_actor,
)
from labelward.store_admin_types import EventRow
from tests.http_helper import HttpDay


def entry(actor: str | None) -> EventRow:
    return {
        "id": 1,
        "batch_id": None,
        "item_id": None,
        "kind": "backup-created",
        "actor": actor,
        "detail": "backup",
        "created_at": "2026-12-30T00:00:00+00:00",
    }


class BackupMedianDecisionsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.tmp = tempfile.TemporaryDirectory(dir=".")
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.day.close()
        self.tmp.cleanup()

    def create(self, actor: str, count: int) -> str:
        backup_path = ""
        for _ in range(count):
            backup = self.store.create_backup(
                str(self.root / "backups"), created_by=actor
            )
            backup_path = str(backup["backup_path"])
        return backup_path

    def test_median_beside_register_counts_and_every_csv_row(self) -> None:
        status, empty = self.day.get("/backup/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 0", empty)
        self.assertIn("Median backup decisions per actor: undefined", empty)
        status, empty_csv = self.day.get("/backup/decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(
            list(csv.reader(io.StringIO(empty_csv))),
            [["decision", "detail", "by", "when", "median_backup_decisions_per_actor"]],
        )

        first = self.create("Alpha5059", 3)
        self.create("Gamma5059", 2)
        self.store.restore_backup(
            first,
            str(self.root / "restored.sqlite3"),
            actor="Beta5059",
        )

        status, sheet = self.day.get("/backup/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 6", sheet)
        self.assertIn("created 5", sheet)
        self.assertIn("restored 1", sheet)
        self.assertIn("Median backup decisions per actor: 2.00", sheet)

        status, text = self.day.get("/backup/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(
            rows[0],
            ["decision", "detail", "by", "when", "median_backup_decisions_per_actor"],
        )
        self.assertEqual(len(rows), 7)
        self.assertEqual([row[4] for row in rows[1:]], ["2.00"] * 6)

        self.create("Delta5059", 4)
        status, sheet = self.day.get("/backup/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 10", sheet)
        self.assertIn("Median backup decisions per actor: 2.50", sheet)
        status, text = self.day.get("/backup/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 11)
        self.assertEqual([row[4] for row in rows[1:]], ["2.50"] * 10)

    def test_unrecorded_actor_stays_outside_the_median(self) -> None:
        self.assertIsNone(median_backup_decisions_per_actor([]))
        self.assertIsNone(median_backup_decisions_per_actor([entry(None)]))
        self.assertEqual(
            median_backup_decisions_per_actor(
                [entry("Alpha5059"), entry(None), entry("Alpha5059")]
            ),
            Fraction(2),
        )


if __name__ == "__main__":
    unittest.main()
