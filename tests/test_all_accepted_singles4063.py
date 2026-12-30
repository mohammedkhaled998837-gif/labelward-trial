"""Printable accepted singles register across batches.

Hand-calculated first: Alpha4063 4 tasks, Sara4063 + Omar4063
overlap 0, t-1..t-3 submitted positive, t-4 pending; accept t-1
by "=Lead <4063>" why "=clear <4063>", accept-all Mona4063 takes
t-2 and t-3 => 3 accepted singles. Beta4063 2 tasks, Dana4063
submits both negative, accept t-1 Karim4063 => 1, t-2 unaccepted
and absent. Gamma4063 none. Register newest batch first:
Accepted singles 4, Batches 2, Acceptors 3, Beta row before the
Alpha rows, CSV header + 4, formula cells escaped. Empty:
Accepted singles 0 named, CSV header only. Both read the same
quality single_labeled_tasks rows the per-batch sheet reads.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from labelward.store import Store
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def make_batch(store: Store, name: str, tasks: int) -> int:
    lines = "\n".join(f"t-{i},text {i}" for i in range(1, tasks + 1))
    result = parse_csv(f"id,text\n{lines}\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    return int(batch_id)


class AllAcceptedSingles4063Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def test_register_across_batches_and_empty(self) -> None:
        day = self.day
        status, sheet = day.get("/all-accepted-singles/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable accepted singles across batches", sheet)
        self.assertIn("Accepted singles 0", sheet)
        self.assertIn("No single label has been accepted", sheet)
        status, raw = day.get("/all-accepted-singles.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)

        alpha = make_batch(self.store, "Alpha4063", 4)
        beta = make_batch(self.store, "Beta4063", 2)
        make_batch(self.store, "Gamma4063", 2)
        sara, _ = self.store.add_labeler("Sara4063")
        omar, _ = self.store.add_labeler("Omar4063")
        dana, _ = self.store.add_labeler("Dana4063")
        self.store.assign_batch(alpha, [sara["id"], omar["id"]], 0)
        for labeler in (sara, omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                if assignment["external_id"] in ("t-1", "t-2", "t-3"):
                    self.store.submit(assignment["id"], [{"label": "positive"}])
        items = {i["external_id"]: i for i in self.store.list_items(alpha)}
        self.store.accept_single(items["t-1"]["id"], "=Lead <4063>", "=clear <4063>")
        self.assertEqual(
            self.store.accept_all_singles(alpha, "Mona4063", "Tail accepted."),
            ["t-2", "t-3"],
        )
        self.store.assign_batch(beta, [dana["id"]], 0)
        for assignment in self.store.assignments_for_labeler(dana["id"]):
            self.store.submit(assignment["id"], [{"label": "negative"}])
        beta_items = {i["external_id"]: i for i in self.store.list_items(beta)}
        self.store.accept_single(beta_items["t-1"]["id"], "Karim4063", "Checked.")

        status, page = day.get(f"/batch/{alpha}")
        self.assertEqual(status, 200)
        self.assertIn("/all-accepted-singles/print", page)
        self.assertIn("/all-accepted-singles.csv", page)

        status, sheet = day.get("/all-accepted-singles/print")
        self.assertEqual(status, 200)
        self.assertIn("Accepted singles 4", sheet)
        self.assertIn("Batches 2", sheet)
        self.assertIn("Acceptors 3", sheet)
        self.assertIn("Beta4063", sheet)
        self.assertIn("Alpha4063", sheet)
        self.assertNotIn("Gamma4063", sheet)
        self.assertIn("=Lead &lt;4063&gt;", sheet)
        self.assertIn("=clear &lt;4063&gt;", sheet)
        self.assertLess(sheet.index("Beta4063"), sheet.index("Alpha4063"))
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by / date", sheet)
        self.assertIn("Reviewed by / date", sheet)

        status, raw = day.get("/all-accepted-singles.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            [
                "batch",
                "task",
                "final",
                "labeled_by",
                "accepted_by",
                "why",
                "when",
                "median_accepted_singles_per_batch",
                "median_all_accepted_singles_per_acceptor",
            ],
        )
        self.assertEqual([r[-2] for r in rows[1:]], ["2.00"] * 4)
        self.assertEqual([r[-1] for r in rows[1:]], ["1.00"] * 4)
        self.assertEqual(len(rows), 1 + 4)
        self.assertEqual(
            [r[0] for r in rows[1:]],
            ["Beta4063", "Alpha4063", "Alpha4063", "Alpha4063"],
        )
        self.assertEqual([r[1] for r in rows[1:]], ["t-1", "t-1", "t-2", "t-3"])
        self.assertEqual(rows[1][2], "negative")
        self.assertEqual(rows[2][2], "positive")
        flat = [cell for row in rows for cell in row]
        self.assertIn("'=Lead <4063>", flat)
        self.assertIn("'=clear <4063>", flat)
        self.assertIn("Karim4063", flat)
        self.assertIn("Mona4063", flat)


if __name__ == "__main__":
    unittest.main()
