"""Printable rework queue sheet: same report as screen and CSV.

Hand-calculated first: t-1 Sara positive / Omar negative, final
positive; t-2 Sara negative / Omar positive, final negative; t-3
agreed, t-4 disagreed but unadjudicated — candidates t-1 and t-2
only. Entries t-1 Omar done, t-2 Omar open, t-1 =Sara open, and
t-2 Sara done then withdrawn give standing 3, open 2, done 1,
withdrawn 1, done share 1/3 = 33.33%, open by assignee Omar 1 and
=Sara 1, open tasks t-1 and t-2. An empty queue has done share
undefined, never 0.00%.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class ReworkPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\nt-1,one\nt-2,two\nt-3,three\nt-4,four\n", LABELS)
        batch_id, _ = self.store.create_batch_from_import(
            "=rework-print", "classification", LABELS, "csv", result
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
        for external, final in (("t-1", "positive"), ("t-2", "negative")):
            self.store.adjudicate(
                self.items[external], [{"label": final}], "lead decision", "QA lead"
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

    def test_print_sheet_matches_worked_example(self) -> None:
        store, batch_id = self.store, self.batch_id
        # Empty queue: the sheet says so, share undefined, no form.
        status, page = self.day.get(f"/batch/{batch_id}/rework-queue/print")
        self.assertEqual(status, 200)
        self.assertIn("Rework queue sheet", page)
        self.assertIn("No rework assigned yet", page)
        self.assertIn("undefined", page)
        self.assertNotIn("0.00%", page)
        self.assertNotIn("<form", page)

        self.add(
            "t-1",
            "Omar",
            "done",
            done_date="2027-01-16",
            done_by="Omar",
            done_note="redone and checked",
        )
        self.add("t-2", "Omar", "open")
        self.add("t-1", "=Sara", "open")
        withdrawn = self.add(
            "t-2",
            "Sara",
            "done",
            done_date="2027-01-17",
            done_by="Sara",
            done_note="redone and checked",
        )
        store.withdraw_rework_queue_item(
            batch_id, withdrawn, "assigned twice by mistake", "QA lead"
        )
        report = store.rework_queue(batch_id)
        self.assertEqual(
            (
                report["standing"],
                report["open"],
                report["done"],
                report["withdrawn"],
            ),
            (3, 2, 1, 1),
        )
        self.assertEqual(str(report["percent_done"]), "33.33")
        self.assertEqual(report["open_by_assignee"], {"Omar": 1, "=Sara": 1})
        self.assertEqual(report["open_items"], ["t-1", "t-2"])

        status, screen = self.day.get(f"/batch/{batch_id}/rework-queue")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{batch_id}/rework-queue/print", screen)

        status, page = self.day.get(f"/batch/{batch_id}/rework-queue/print")
        self.assertEqual(status, 200)
        for needle in (
            "Rework queue sheet",
            "=rework-print",
            "33.33%",
            "Omar 1",
            "=Sara 1",
            "t-1",
            "t-2",
            "positive",
            "negative",
            "redo t-1 against the final",
            "2027-01-16",
            "redone and checked",
            "withdrawn",
            "Prepared by",
            "Reviewed by",
        ):
            self.assertIn(needle, page)
        for control in ("<form", "<input", "<button", "<select", "<nav"):
            self.assertNotIn(control, page)

        # The CSV carries the same numbers, formula cells escaped.
        status, raw = self.day.get(f"/batch/{batch_id}/rework-queue.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertEqual(len(rows), 4)
        self.assertEqual({r["percent_done"] for r in rows}, {"33.33"})
        self.assertEqual({r["open"] for r in rows}, {"2"})
        self.assertIn("'=Sara", {r["assignee"] for r in rows})

        status, _ = self.day.get("/batch/999999/rework-queue/print")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
