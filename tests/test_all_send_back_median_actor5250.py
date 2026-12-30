"""Median send-back decisions per actor across batches.

Hand-calculated first: Lead5250 records 3 send-back decisions
across batches (send back, recall, send back again), Dana5250
records 2 and Mona5250 records 1, so the per-actor counts sort
to 1/2/3 and the median is 2.00 beside Decisions 6 on the
printable register and every CSV row. Adding Delta5250 with 4
decisions makes the counts 1/2/3/4 and the even median
(2 + 3) / 2 = 2.50 beside Decisions 10. A decision with no
recorded actor stays outside, an actor with no recorded
decision is not invented as a zero, and with no named actor at
all the median is undefined, never 0. Unit counts 7/1/7/12 sort
to 1/7/7/12, median 7.
"""

import csv
import io
import unittest
from fractions import Fraction
from typing import cast

from labelward.import_csv import parse_csv
from labelward.pages.all_send_back_decisions_print import (
    median_all_send_back_decisions_per_actor,
)
from labelward.store_work_manage import SendBackDecisionRow4000
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def entries(counts: dict[str | None, int]) -> list[SendBackDecisionRow4000]:
    rows: list[SendBackDecisionRow4000] = []
    for actor, count in counts.items():
        for _ in range(count):
            rows.append(
                cast(
                    SendBackDecisionRow4000,
                    {
                        "kind": "rework_requested",
                        "batch_name": "Batch5250",
                        "detail": "task t-1",
                        "actor": actor,
                        "created_at": "2027-01-01T00:00:00+00:00",
                    },
                )
            )
    return rows


class AllSendBackMedianActor5250Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def batch(self, name: str) -> dict[str, int]:
        result = parse_csv("id,text\nt-1,one\nt-2,two\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        sara, _ = self.store.add_labeler(f"Sara-{name}")
        omar, _ = self.store.add_labeler(f"Omar-{name}")
        self.store.assign_batch(batch_id, [sara["id"], omar["id"]], 0)
        items = {
            row["external_id"]: row["id"] for row in self.store.list_items(batch_id)
        }
        assignments: dict[str, int] = {}
        for external in ("t-1", "t-2"):
            assignment = self.store.db.execute(
                "SELECT id FROM assignments WHERE item_id = ?",
                (items[external],),
            ).fetchone()
            assignments[external] = int(assignment["id"])
            self.store.submit(assignments[external], [{"label": "positive"}])
        return assignments

    def test_median_unit_counts(self) -> None:
        self.assertEqual(
            median_all_send_back_decisions_per_actor(
                entries({"A5250": 7, "B5250": 1, "C5250": 7, "D5250": 12, None: 5})
            ),
            Fraction(7),
        )
        self.assertEqual(
            median_all_send_back_decisions_per_actor(entries({"A5250": 3, "B5250": 4})),
            Fraction(7, 2),
        )
        self.assertIsNone(median_all_send_back_decisions_per_actor([]))
        self.assertIsNone(
            median_all_send_back_decisions_per_actor(entries({None: 2, "  ": 1}))
        )

    def test_median_on_print_and_csv(self) -> None:
        status, sheet = self.day.get("/send-back-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn(
            "Median send-back decisions per actor across batches: undefined",
            sheet,
        )

        assignments_a = self.batch("Alpha5250")
        assignments_b = self.batch("Beta5250")
        self.store.request_rework(assignments_a["t-1"], "boundary wrong", "Lead5250")
        self.assertTrue(self.store.recall_rework(assignments_a["t-1"], "Lead5250"))
        self.store.request_rework(assignments_a["t-1"], "still wrong", "Lead5250")
        self.store.request_rework(
            assignments_a["t-2"], "label does not fit", "Mona5250"
        )
        self.store.request_rework(assignments_b["t-1"], "checked by hand", "Dana5250")
        self.store.request_rework(assignments_b["t-2"], "checked again", "Dana5250")

        status, sheet = self.day.get("/send-back-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 6", sheet)
        self.assertIn(
            "Median send-back decisions per actor across batches: 2.00",
            sheet,
        )

        status, raw = self.day.get("/send-back-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            [
                "action",
                "batch",
                "detail",
                "by",
                "when",
                "median_send_back_decisions_per_batch",
                "median_all_send_back_decisions_per_actor",
            ],
        )
        self.assertEqual(len(rows), 7)
        self.assertEqual([row[6] for row in rows[1:]], ["2.00"] * 6)

        assignments_c = self.batch("Gamma5250")
        self.store.request_rework(assignments_c["t-1"], "first look", "Delta5250")
        self.assertTrue(self.store.recall_rework(assignments_c["t-1"], "Delta5250"))
        self.store.request_rework(assignments_c["t-1"], "second look", "Delta5250")
        self.assertTrue(self.store.recall_rework(assignments_c["t-1"], "Delta5250"))

        status, sheet = self.day.get("/send-back-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 10", sheet)
        self.assertIn(
            "Median send-back decisions per actor across batches: 2.50",
            sheet,
        )
        status, raw = self.day.get("/send-back-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 11)
        self.assertEqual([row[6] for row in rows[1:]], ["2.50"] * 10)


if __name__ == "__main__":
    unittest.main()
