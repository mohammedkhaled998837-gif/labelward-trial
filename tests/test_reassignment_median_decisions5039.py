"""Median reassignment decisions per batch beside the register.

Hand-calculated first: Alpha5039 records 3 reassignment
decisions (reassign t-1, reassign t-2, remove t-3), Beta5039
records 1 (reassign t-1), Gamma5039 records 2 (reassign t-1,
remove t-2), and a quiet batch records none and stays outside.
Counts sorted 1/2/3, so the median is 2.00 beside Decisions 6
on the printable register and every CSV row. Adding Delta5039
with 4 decisions (reassign t-1, t-2, t-3, remove t-4) makes
counts 1/2/3/4, median (2+3)/2 = 2.50. An empty register is
undefined, never 0, and its CSV is the header only, new column
last. Per named actor (removals record no actor and stay
outside): Lead5039 2, Mona5039 1, Dana5039 1, sorted 1/1/2,
median 1.00; after Delta5039 Lead5039 3, Mona5039 2,
Dana5039 2, sorted 2/2/3, median 2.00.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.import_csv import parse_csv
from labelward.pages.all_reassignment_decisions_print import (
    median_reassignment_decisions_per_batch,
)
from labelward.store import Store
from labelward.store_work_manage import ReassignmentDecisionRow4020
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def make_batch(store: Store, name: str) -> tuple[dict[str, int], int]:
    result = parse_csv("id,text\nt-1,one\nt-2,two\nt-3,three\nt-4,four\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    assert isinstance(batch_id, int)
    sara, _ = store.add_labeler(f"Sara-{name}")
    omar, _ = store.add_labeler(f"Omar-{name}")
    mona, _ = store.add_labeler(f"Mona-{name}")
    store.assign_batch(batch_id, [sara["id"], omar["id"]], 0)
    assignments: dict[str, int] = {}
    for item in store.list_items(batch_id):
        assignment = store.db.execute(
            "SELECT id FROM assignments WHERE item_id = ?", (item["id"],)
        ).fetchone()
        assignments[item["external_id"]] = int(assignment["id"])
    return assignments, int(mona["id"])


class ReassignmentMedianDecisions5039Test(unittest.TestCase):
    def test_median_unit_counts(self) -> None:
        def entries(
            counts: dict[str, int],
        ) -> list[ReassignmentDecisionRow4020]:
            return [
                {
                    "kind": "assignment_reassigned",
                    "batch_name": name,
                    "detail": "",
                    "actor": "",
                    "created_at": "",
                }
                for name, count in counts.items()
                for _ in range(count)
            ]

        self.assertEqual(
            median_reassignment_decisions_per_batch(
                entries({"Alpha5039": 3, "Beta5039": 1, "Gamma5039": 2})
            ),
            Fraction(2),
        )
        self.assertEqual(
            median_reassignment_decisions_per_batch(
                entries({"Alpha5039": 1, "Beta5039": 4})
            ),
            Fraction(5, 2),
        )
        self.assertIsNone(median_reassignment_decisions_per_batch([]))

    def test_median_beside_register_counts_print_and_csv(self) -> None:
        day = HttpDay()
        try:
            store = day.store
            alpha, mona_a = make_batch(store, "Alpha5039")
            beta, mona_b = make_batch(store, "Beta5039")
            gamma, mona_g = make_batch(store, "Gamma5039")
            make_batch(store, "Quiet5039")
            store.reassign_assignment(alpha["t-1"], mona_a, "Lead5039")
            store.reassign_assignment(alpha["t-2"], mona_a, "Mona5039")
            self.assertTrue(store.remove_assignment(alpha["t-3"]))
            store.reassign_assignment(beta["t-1"], mona_b, "Dana5039")
            store.reassign_assignment(gamma["t-1"], mona_g, "Lead5039")
            self.assertTrue(store.remove_assignment(gamma["t-2"]))

            status, sheet = day.get("/reassignment-decisions/print")
            self.assertEqual(status, 200)
            self.assertIn("Decisions 6", sheet)
            self.assertIn("Median reassignment decisions per batch: 2.00", sheet)
            self.assertIn(
                "Median reassignment decisions per actor across batches: 1.00",
                sheet,
            )

            status, raw = day.get("/reassignment-decisions.csv")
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
                    "median_reassignment_decisions_per_batch",
                    "median_all_reassignment_decisions_per_actor",
                ],
            )
            self.assertEqual(len(rows), 1 + 6)
            self.assertEqual([r[5] for r in rows[1:]], ["2.00"] * 6)
            self.assertEqual([r[6] for r in rows[1:]], ["1.00"] * 6)

            delta, mona_d = make_batch(store, "Delta5039")
            store.reassign_assignment(delta["t-1"], mona_d, "Lead5039")
            store.reassign_assignment(delta["t-2"], mona_d, "Mona5039")
            store.reassign_assignment(delta["t-3"], mona_d, "Dana5039")
            self.assertTrue(store.remove_assignment(delta["t-4"]))

            status, sheet = day.get("/reassignment-decisions/print")
            self.assertEqual(status, 200)
            self.assertIn("Decisions 10", sheet)
            self.assertIn("Median reassignment decisions per batch: 2.50", sheet)
            self.assertIn(
                "Median reassignment decisions per actor across batches: 2.00",
                sheet,
            )
            status, raw = day.get("/reassignment-decisions.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(len(rows), 1 + 10)
            self.assertEqual([r[5] for r in rows[1:]], ["2.50"] * 10)
            self.assertEqual([r[6] for r in rows[1:]], ["2.00"] * 10)
        finally:
            day.close()

    def test_empty_register_undefined_header_only(self) -> None:
        empty = HttpDay()
        try:
            status, sheet = empty.get("/reassignment-decisions/print")
            self.assertEqual(status, 200)
            self.assertIn("Decisions 0", sheet)
            self.assertIn(
                "Median reassignment decisions per batch: undefined",
                sheet,
            )
            status, raw = empty.get("/reassignment-decisions.csv")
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
                        "median_reassignment_decisions_per_batch",
                        "median_all_reassignment_decisions_per_actor",
                    ]
                ],
            )
        finally:
            empty.close()


if __name__ == "__main__":
    unittest.main()
