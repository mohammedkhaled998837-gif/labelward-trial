"""Labeler load balance: open load vs capacity the lead declares.

Hand-calculated first:
- Sara: batch A 6 tasks, 3 submitted, 1 sent back (pending 3,
  rework 1, submitted 2); batch C 2 pending. Open 6.
- Omar: batch B 4 tasks, 1 submitted: pending 3, open 3.
- =Mona: no assignments, open 0.
- Batch D archived with Omar's 2 assignments still pending:
  archived open 2 named beside the totals, never in load.
- Capacities Sara=5, Omar=3: Sara 120.00% over, headroom -1;
  Omar 100.00% at capacity, headroom 0; =Mona no capacity
  declared, utilization undefined. Totals open 9, declared
  capacity 8, headroom -1, 1 over.
"""

import csv
import io
import unittest
from urllib.parse import urlencode

from labelward.import_csv import parse_csv
from labelward.store_batches_labelers import LabelerRow
from labelward.store_common import StoreError
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class LabelerLoadTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.sara, _ = self.store.add_labeler("Sara")
        self.omar, _ = self.store.add_labeler("Omar")
        self.store.add_labeler("=Mona")
        batch_a = self._batch("batch-a", 6, [self.sara])
        mine = self._mine(batch_a, self.sara)
        for assignment in mine[:3]:
            self._submit(assignment["id"])
        self.store.request_rework(mine[0]["id"], "redo this one", "QA lead")
        batch_b = self._batch("batch-b", 4, [self.omar])
        self._submit(self._mine(batch_b, self.omar)[0]["id"])
        self._batch("batch-c", 2, [self.sara])
        batch_d = self._batch("batch-d", 2, [self.omar])
        for assignment in self._mine(batch_d, self.omar):
            self.store.exclude_item(
                assignment["item_id"], "client withdrew these", "QA lead"
            )
        self.store.archive_batch(batch_d, "QA lead", "finished and filed")

    def tearDown(self) -> None:
        self.day.close()

    def _batch(
        self, name: str, tasks: int, labelers: list[LabelerRow], overlap: int = 0
    ) -> int:
        lines = ["id,text"] + [f"{name}-{i},message {i}" for i in range(tasks)]
        result = parse_csv("\n".join(lines) + "\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.store.assign_batch(batch_id, [row["id"] for row in labelers], overlap)
        return batch_id

    def _mine(self, batch_id: int, labeler: LabelerRow) -> list[dict[str, int]]:
        return [
            a
            for a in self.store.assignments_for_labeler(labeler["id"])
            if a["batch_id"] == batch_id
        ]

    def _submit(self, assignment_id: int) -> None:
        self.store.submit(
            assignment_id,
            [{"label": "positive", "bbox": None, "coord": None}],
        )

    def test_open_load_against_declared_capacity(self) -> None:
        store, day = self.store, self.day
        report = store.labeler_load("Sara=5\nOmar=3")
        rows = {r["labeler"]: r for r in report["rows"]}
        self.assertEqual(
            (rows["Sara"]["pending"], rows["Sara"]["rework"], rows["Sara"]["open"]),
            (5, 1, 6),
        )
        self.assertEqual(rows["Sara"]["capacity"], 5)
        self.assertEqual(rows["Sara"]["headroom"], -1)
        self.assertEqual(str(rows["Sara"]["utilization_percent"]), "120.00")
        self.assertEqual(rows["Sara"]["status"], "over")
        self.assertEqual(
            (rows["Omar"]["pending"], rows["Omar"]["rework"], rows["Omar"]["open"]),
            (3, 0, 3),
        )
        self.assertEqual(str(rows["Omar"]["utilization_percent"]), "100.00")
        self.assertEqual(rows["Omar"]["status"], "at capacity")
        self.assertEqual(rows["Omar"]["headroom"], 0)
        self.assertEqual(rows["=Mona"]["open"], 0)
        self.assertIsNone(rows["=Mona"]["capacity"])
        self.assertIsNone(rows["=Mona"]["utilization_percent"])
        self.assertEqual(rows["=Mona"]["status"], "no capacity declared")
        self.assertEqual(report["open_total"], 9)
        self.assertEqual(report["capacity_total"], 8)
        self.assertEqual(report["headroom_total"], -1)
        self.assertEqual(report["over_count"], 1)
        self.assertEqual(report["archived_open"], 2)

        query = urlencode({"capacities": "Sara=5\nOmar=3"})
        status, page = day.get(f"/labeler-load?{query}")
        self.assertEqual(status, 200)
        for text in ("Labeler load", "Sara", "120.00", "over", "undefined"):
            self.assertIn(text, page)
        status, raw, _ = day.request("GET", f"/labeler-load.csv?{query}")
        self.assertEqual(status, 200)
        rows_csv = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
        self.assertEqual(
            rows_csv[0],
            [
                "labeler",
                "pending",
                "rework",
                "open",
                "capacity",
                "headroom",
                "utilization_percent",
                "share_of_open_load_percent",
                "median_open_load",
                "status",
            ],
        )
        by_name = {row[0]: row for row in rows_csv[1:]}
        self.assertEqual(
            by_name["Sara"],
            ["Sara", "5", "1", "6", "5", "-1", "120.00", "66.67", "3.00", "over"],
        )
        self.assertEqual(by_name["'=Mona"][6], "undefined")
        self.assertEqual(by_name["'=Mona"][7], "0.00")
        self.assertEqual(by_name["'=Mona"][8], "3.00")
        self.assertEqual(by_name["'=Mona"][9], "no capacity declared")

    def test_no_capacity_declared_asks_and_csv_refuses(self) -> None:
        store, day = self.store, self.day
        report = store.labeler_load(None)
        self.assertFalse(report["capacities_entered"])
        self.assertEqual(report["open_total"], 9)
        status, page = day.get("/labeler-load")
        self.assertEqual(status, 200)
        self.assertIn("Sara", page)
        with self.assertRaises(StoreError) as caught:
            store.labeler_load_csv(None)
        self.assertIn("no default", str(caught.exception))
        status, raw, _ = day.request("GET", "/labeler-load.csv")
        self.assertEqual(status, 400)
        self.assertIn("no default", raw.decode("utf-8"))

    def test_zero_capacity_is_over_with_undefined_utilization(self) -> None:
        report = self.store.labeler_load("Sara=0\nOmar=10")
        rows = {r["labeler"]: r for r in report["rows"]}
        self.assertEqual(rows["Sara"]["status"], "over")
        self.assertIsNone(rows["Sara"]["utilization_percent"])
        self.assertEqual(rows["Sara"]["headroom"], -6)
        self.assertEqual(str(rows["Omar"]["utilization_percent"]), "30.00")
        self.assertEqual(rows["Omar"]["status"], "room")

    def test_bad_capacities_refused_by_name(self) -> None:
        for text, named in (
            ("Sara", "labeler=capacity"),
            ("Sara=", "blank"),
            ("Sara=five", "not a whole number"),
            ("Sara=-1", "negative"),
            ("Sara=5\nsara=3", "twice"),
            ("Nobody=5", "not a labeler"),
        ):
            with self.subTest(text=text):
                with self.assertRaises(StoreError) as caught:
                    self.store.labeler_load(text)
                self.assertIn(named, str(caught.exception))

    def test_huge_written_capacity_refused_or_read_as_written(self) -> None:
        # Hand-read: 5000 zeros before 5 is the capacity 5, in
        # either digit set; 5000 nines is no task count and is
        # refused by name; a superscript two is not a capacity.
        for text in ("Sara=" + "0" * 5000 + "5", "Sara=" + "٠" * 5000 + "٥"):
            report = self.store.labeler_load(text)
            rows = {r["labeler"]: r for r in report["rows"]}
            self.assertEqual(rows["Sara"]["capacity"], 5)
            self.assertEqual(rows["Sara"]["headroom"], -1)
        for text, named in (
            ("Sara=" + "9" * 5000, "too large"),
            ("Sara=²", "not a whole number"),
        ):
            with self.subTest(named=named):
                with self.assertRaises(StoreError) as caught:
                    self.store.labeler_load(text)
                self.assertIn(named, str(caught.exception))


if __name__ == "__main__":
    unittest.main()
