"""Rework queue built only from adjudicated disagreements.

Hand-calculated first: t-1 Sara positive / Omar negative, final
positive; t-2 Sara negative / Omar positive, final negative; t-3
agreed positive and adjudicated (not a candidate); t-4 disagreed but
unadjudicated (not a candidate). Candidates are t-1 and t-2 only.
Four queue entries (t-1 Omar done, t-2 Omar open, t-1 =Sara open,
t-2 Sara done) are standing 4, open 2, done 2, done share 50.00%,
open by assignee Omar 1 and =Sara 1, open tasks t-1 and t-2.
Correcting =Sara on t-1 to done gives done 3, 75.00%. Withdrawing
Sara on t-2 gives standing 3, done 2, 66.67%, withdrawn 1;
restoring returns 75.00%. No entries at all has share undefined.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from labelward.store_common import StoreError
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class ReworkQueueTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\nt-1,one\nt-2,two\nt-3,three\nt-4,four\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "rework-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        sara, _ = self.store.add_labeler("Sara")
        omar, _ = self.store.add_labeler("Omar")
        self.store.assign_batch(batch_id, [sara["id"], omar["id"]], 4)
        self.items = {
            row["external_id"]: row["id"] for row in self.store.list_items(batch_id)
        }
        answers = {
            "t-1": ("positive", "negative"),
            "t-2": ("negative", "positive"),
            "t-3": ("positive", "positive"),
            "t-4": ("positive", "negative"),
        }
        for external, (sara_label, omar_label) in answers.items():
            for labeler, label in (
                (sara["id"], sara_label),
                (omar["id"], omar_label),
            ):
                assignment = self.store.db.execute(
                    "SELECT id FROM assignments WHERE item_id = ? AND labeler_id = ?",
                    (self.items[external], labeler),
                ).fetchone()
                self.store.submit(int(assignment["id"]), [{"label": label}])
        for external, final in (
            ("t-1", "positive"),
            ("t-2", "negative"),
            ("t-3", "positive"),
        ):
            self.store.adjudicate(
                self.items[external],
                [{"label": final}],
                "lead decision",
                "QA lead",
            )

    def tearDown(self) -> None:
        self.day.close()

    def add(self, external: str, assignee: str, state: str, **kw: str) -> int:
        return int(
            self.store.add_rework_queue_item(
                self.batch_id,
                self.items[external],
                assignee,
                "2027-01-15",
                f"redo {external} against the final",
                state,
                "QA lead",
                **kw,
            )
        )

    def test_queue_counts_and_done_share(self) -> None:
        store, day, batch_id = self.store, self.day, self.batch_id
        empty = store.rework_queue(batch_id)
        self.assertEqual(empty["standing"], 0)
        self.assertIsNone(empty["percent_done"])
        self.assertEqual(
            [c["external_id"] for c in empty["candidates"]], ["t-1", "t-2"]
        )
        self.assertEqual(empty["candidates"][0]["final_label"], "positive")

        done_kw = {
            "done_date": "2027-01-16",
            "done_by": "Omar",
            "done_note": "redone and checked",
        }
        self.add("t-1", "Omar", "done", **done_kw)
        self.add("t-2", "Omar", "open")
        sara_open = self.add("t-1", "=Sara", "open")
        sara_done = self.add(
            "t-2",
            "Sara",
            "done",
            done_date="2027-01-17",
            done_by="Sara",
            done_note="redone and checked",
        )
        report = store.rework_queue(batch_id)
        self.assertEqual(
            (report["standing"], report["open"], report["done"]), (4, 2, 2)
        )
        self.assertEqual(str(report["percent_done"]), "50.00")
        self.assertEqual(report["open_by_assignee"], {"Omar": 1, "=Sara": 1})
        self.assertEqual(report["open_items"], ["t-1", "t-2"])

        store.correct_rework_queue_item(
            batch_id,
            sara_open,
            self.items["t-1"],
            "=Sara",
            "2027-01-15",
            "redo t-1 against the final",
            "done",
            "rework finished",
            "QA lead",
            done_date="2027-01-18",
            done_by="Sara",
            done_note="redone and checked",
        )
        report = store.rework_queue(batch_id)
        self.assertEqual((report["open"], report["done"]), (1, 3))
        self.assertEqual(str(report["percent_done"]), "75.00")

        store.withdraw_rework_queue_item(
            batch_id, sara_done, "assigned twice by mistake", "QA lead"
        )
        report = store.rework_queue(batch_id)
        self.assertEqual(
            (report["standing"], report["done"], report["withdrawn"]),
            (3, 2, 1),
        )
        self.assertEqual(str(report["percent_done"]), "66.67")
        store.restore_rework_queue_item(
            batch_id, sara_done, "assignment stands", "QA lead"
        )
        report = store.rework_queue(batch_id)
        self.assertEqual((report["standing"], report["done"]), (4, 3))
        self.assertEqual(str(report["percent_done"]), "75.00")

        status, page = day.get(f"/batch/{batch_id}/rework-queue")
        self.assertEqual(status, 200)
        self.assertIn("Rework queue", page)
        self.assertIn("75.00%", page)
        self.assertIn("t-1", page)
        self.assertNotIn('value="open" selected', page)
        status, batch_page = day.get(f"/batch/{batch_id}")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{batch_id}/rework-queue", batch_page)

        status, raw = day.get(f"/batch/{batch_id}/rework-queue.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertEqual(len(rows), 4)
        self.assertEqual({r["percent_done"] for r in rows}, {"75.00"})
        self.assertEqual({r["open"] for r in rows}, {"1"})
        self.assertIn("'=Sara", {r["assignee"] for r in rows})

    def test_refusals_name_the_problem_and_save_nothing(self) -> None:
        store, batch_id = self.store, self.batch_id
        self.add("t-1", "Omar", "open")
        done_kw = {
            "done_date": "2027-01-16",
            "done_by": "Omar",
            "done_note": "redone",
        }
        bad = [
            ("t-3", "Omar", "open", {}),  # agreed, not a disagreement
            ("t-4", "Omar", "open", {}),  # disagreed, not adjudicated
            ("t-1", "omar", "open", {}),  # same task+assignee standing
            ("t-2", "", "open", {}),
            ("t-2", "Omar", "", {}),
            ("t-2", "Omar", "closed", {}),
            ("t-2", "Omar", "done", {}),
            ("t-2", "Omar", "done", {"done_date": "2027-01-16"}),
            ("t-2", "Omar", "open", done_kw),
            (
                "t-2",
                "Omar",
                "done",
                {**done_kw, "done_date": "2027-01-14"},
            ),
        ]
        for external, assignee, state, kw in bad:
            with self.assertRaises(StoreError, msg=(external, assignee, state)):
                self.add(external, assignee, state, **kw)
        with self.assertRaises(StoreError):
            store.add_rework_queue_item(
                batch_id,
                self.items["t-2"],
                "Omar",
                "",
                "redo",
                "open",
                "QA lead",
            )
        with self.assertRaises(StoreError):
            store.add_rework_queue_item(
                batch_id,
                self.items["t-2"],
                "Omar",
                "2027-01-15",
                "",
                "open",
                "QA lead",
            )
        with self.assertRaises(StoreError):
            store.add_rework_queue_item(
                999999,
                self.items["t-2"],
                "Omar",
                "2027-01-15",
                "redo",
                "open",
                "QA lead",
            )
        report = store.rework_queue(batch_id)
        self.assertEqual((report["standing"], report["open"]), (1, 1))


if __name__ == "__main__":
    unittest.main()
