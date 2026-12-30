"""Median send-back decisions per batch beside the register.

Hand-calculated first: Alpha5019 records 3 send-back decisions
(send t-1 back, send t-2 back, recall t-2), Beta5019 records 1
(send t-1 back), Gamma5019 records 2 (send t-1 and t-2 back),
and a quiet batch records none and stays outside. Counts sorted
1/2/3, so the median is 2.00 beside Decisions 6 on the printable
register and every CSV row. Adding Delta5019 with 4 decisions
(send t-1, t-2, t-3 back, recall t-1) makes counts 1/2/3/4,
median (2+3)/2 = 2.50. An empty register is undefined, never 0,
and its CSV is the header only, new column last. Per actor:
Lead5019 2, Mona5019 2, Karim5019 1, Dana5019 1, sorted
1/1/2/2, median 1.50; after Delta5019 counts 3/3/2/2 sorted
2/2/3/3, median 2.50.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.import_csv import parse_csv
from labelward.pages.all_send_back_decisions_print import (
    median_send_back_decisions_per_batch,
)
from labelward.store import Store
from labelward.store_work_manage import SendBackDecisionRow4000
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def make_batch(store: Store, name: str) -> dict[str, int]:
    result = parse_csv("id,text\nt-1,one\nt-2,two\nt-3,three\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    assert isinstance(batch_id, int)
    sara, _ = store.add_labeler(f"Sara-{name}")
    omar, _ = store.add_labeler(f"Omar-{name}")
    store.assign_batch(batch_id, [sara["id"], omar["id"]], 0)
    assignments: dict[str, int] = {}
    for item in store.list_items(batch_id):
        assignment = store.db.execute(
            "SELECT id FROM assignments WHERE item_id = ?", (item["id"],)
        ).fetchone()
        assignment_id = int(assignment["id"])
        assignments[item["external_id"]] = assignment_id
        store.submit(assignment_id, [{"label": "positive"}])
    return assignments


class SendBackMedianDecisions5019Test(unittest.TestCase):
    def test_median_unit_counts(self) -> None:
        def entries(counts: dict[str, int]) -> list[SendBackDecisionRow4000]:
            return [
                {
                    "kind": "rework_requested",
                    "batch_name": name,
                    "detail": "",
                    "actor": "",
                    "created_at": "",
                }
                for name, count in counts.items()
                for _ in range(count)
            ]

        self.assertEqual(
            median_send_back_decisions_per_batch(
                entries({"Alpha5019": 3, "Beta5019": 1, "Gamma5019": 2})
            ),
            Fraction(2),
        )
        self.assertEqual(
            median_send_back_decisions_per_batch(
                entries({"Alpha5019": 1, "Beta5019": 4})
            ),
            Fraction(5, 2),
        )
        self.assertIsNone(median_send_back_decisions_per_batch([]))

    def test_median_beside_register_counts_print_and_csv(self) -> None:
        day = HttpDay()
        try:
            store = day.store
            alpha = make_batch(store, "Alpha5019")
            beta = make_batch(store, "Beta5019")
            gamma = make_batch(store, "Gamma5019")
            make_batch(store, "Quiet5019")
            store.request_rework(alpha["t-1"], "boundary wrong", "Lead5019")
            store.request_rework(alpha["t-2"], "label does not fit", "Mona5019")
            self.assertTrue(store.recall_rework(alpha["t-2"], "Karim5019"))
            store.request_rework(beta["t-1"], "checked by hand", "Dana5019")
            store.request_rework(gamma["t-1"], "boundary wrong", "Lead5019")
            store.request_rework(gamma["t-2"], "label does not fit", "Mona5019")

            status, sheet = day.get("/send-back-decisions/print")
            self.assertEqual(status, 200)
            self.assertIn("Decisions 6", sheet)
            self.assertIn("Median send-back decisions per batch: 2.00", sheet)
            self.assertIn(
                "Median send-back decisions per actor across batches: 1.50",
                sheet,
            )

            status, raw = day.get("/send-back-decisions.csv")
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
            self.assertEqual(len(rows), 1 + 6)
            self.assertEqual([r[5] for r in rows[1:]], ["2.00"] * 6)
            self.assertEqual([r[6] for r in rows[1:]], ["1.50"] * 6)

            delta = make_batch(store, "Delta5019")
            store.request_rework(delta["t-1"], "boundary wrong", "Lead5019")
            store.request_rework(delta["t-2"], "label does not fit", "Mona5019")
            store.request_rework(delta["t-3"], "checked by hand", "Dana5019")
            self.assertTrue(store.recall_rework(delta["t-1"], "Karim5019"))

            status, sheet = day.get("/send-back-decisions/print")
            self.assertEqual(status, 200)
            self.assertIn("Decisions 10", sheet)
            self.assertIn("Median send-back decisions per batch: 2.50", sheet)
            self.assertIn(
                "Median send-back decisions per actor across batches: 2.50",
                sheet,
            )
            status, raw = day.get("/send-back-decisions.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(len(rows), 1 + 10)
            self.assertEqual([r[5] for r in rows[1:]], ["2.50"] * 10)
            self.assertEqual([r[6] for r in rows[1:]], ["2.50"] * 10)
        finally:
            day.close()

    def test_empty_register_undefined_header_only(self) -> None:
        empty = HttpDay()
        try:
            status, sheet = empty.get("/send-back-decisions/print")
            self.assertEqual(status, 200)
            self.assertIn("Decisions 0", sheet)
            self.assertIn("Median send-back decisions per batch: undefined", sheet)
            status, raw = empty.get("/send-back-decisions.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(
                rows,
                [
                    [
                        "action",
                        "batch",
                        "detail",
                        "by",
                        "when",
                        "median_send_back_decisions_per_batch",
                        "median_all_send_back_decisions_per_actor",
                    ]
                ],
            )
        finally:
            empty.close()


if __name__ == "__main__":
    unittest.main()
