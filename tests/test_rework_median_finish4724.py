"""Median days to finish rework beside the done share.

Hand-calculated first: standing done entries finished 1, 9 and 2
days after assignment (assigned 2027-01-10, done 2027-01-11,
2027-01-19 and 2027-01-12), so the sorted finish times are 1, 2, 9
and the median is 2.0 days; the open entry has no finish time and
stays out. Four finish times 1, 2, 9, 10 give (2 + 9) / 2 = 5.5.
Nothing done is undefined, never 0; done the same day is a real
0.0. A withdrawn done entry stays out of the median.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from labelward.rework_queue import ReworkRow, rework_csv, rework_report
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def row(
    entry_id: int,
    assigned: str,
    state: str,
    done: str | None,
    withdrawn: bool = False,
) -> ReworkRow:
    return {
        "id": entry_id,
        "item_id": entry_id,
        "external_id": f"t-{entry_id}",
        "final_label": "positive",
        "assignee": "Sara",
        "assigned_date": assigned,
        "note": "redo",
        "state": state,
        "done_date": done,
        "done_by": "Sara" if done else None,
        "done_note": "redone" if done else None,
        "withdrawn": withdrawn,
    }


class ReworkMedianFinishTest(unittest.TestCase):
    def test_median_finish_days_hand_examples(self) -> None:
        report = rework_report(
            [],
            [
                row(1, "2027-01-10", "done", "2027-01-11"),
                row(2, "2027-01-10", "done", "2027-01-19"),
                row(3, "2027-01-10", "done", "2027-01-12"),
                row(4, "2027-01-10", "open", None),
                row(5, "2027-01-10", "done", "2027-04-20", withdrawn=True),
            ],
        )
        self.assertEqual(str(report["median_days_to_finish"]), "2.0")
        rows = list(csv.DictReader(io.StringIO(rework_csv(report))))
        self.assertEqual({r["median_days_to_finish"] for r in rows}, {"2.0"})

        even = rework_report(
            [],
            [
                row(1, "2027-01-10", "done", "2027-01-11"),
                row(2, "2027-01-10", "done", "2027-01-12"),
                row(3, "2027-01-10", "done", "2027-01-19"),
                row(4, "2027-01-10", "done", "2027-01-20"),
            ],
        )
        self.assertEqual(str(even["median_days_to_finish"]), "5.5")

        same_day = rework_report([], [row(1, "2027-01-10", "done", "2027-01-10")])
        self.assertEqual(str(same_day["median_days_to_finish"]), "0.0")

        nothing_done = rework_report([], [row(1, "2027-01-10", "open", None)])
        self.assertIsNone(nothing_done["median_days_to_finish"])
        rows = list(csv.DictReader(io.StringIO(rework_csv(nothing_done))))
        self.assertEqual(rows[0]["median_days_to_finish"], "")

    def test_screen_print_and_csv_show_median(self) -> None:
        day = HttpDay()
        try:
            store = day.store
            result = parse_csv("id,text\nt-1,one\nt-2,two\n", LABELS)
            self.assertFalse(result["errors"])
            batch_id, _ = store.create_batch_from_import(
                "rework-median", "classification", LABELS, "csv", result
            )
            assert isinstance(batch_id, int)
            sara, _ = store.add_labeler("Sara")
            omar, _ = store.add_labeler("Omar")
            store.assign_batch(batch_id, [sara["id"], omar["id"]], 2)
            items = {r["external_id"]: r["id"] for r in store.list_items(batch_id)}
            for external, sara_label, omar_label, final in (
                ("t-1", "positive", "negative", "positive"),
                ("t-2", "negative", "positive", "negative"),
            ):
                for labeler, label in (
                    (sara["id"], sara_label),
                    (omar["id"], omar_label),
                ):
                    assignment = store.db.execute(
                        "SELECT id FROM assignments "
                        "WHERE item_id = ? AND labeler_id = ?",
                        (items[external], labeler),
                    ).fetchone()
                    store.submit(int(assignment["id"]), [{"label": label}])
                store.adjudicate(items[external], [{"label": final}], "lead", "QA lead")
            for external, assignee, done_date in (
                ("t-1", "Omar", "2027-01-11"),
                ("t-2", "Sara", "2027-01-19"),
                ("t-1", "Sara", "2027-01-12"),
            ):
                store.add_rework_queue_item(
                    batch_id,
                    items[external],
                    assignee,
                    "2027-01-10",
                    f"redo {external}",
                    "done",
                    "QA lead",
                    done_date=done_date,
                    done_by=assignee,
                    done_note="redone and checked",
                )
            store.add_rework_queue_item(
                batch_id,
                items["t-2"],
                "Omar",
                "2027-01-10",
                "redo t-2",
                "open",
                "QA lead",
            )
            report = store.rework_queue(batch_id)
            self.assertEqual(str(report["median_days_to_finish"]), "2.0")

            status, page = day.get(f"/batch/{batch_id}/rework-queue")
            self.assertEqual(status, 200)
            self.assertIn("median 2.0 days to finish", page)
            status, printed = day.get(f"/batch/{batch_id}/rework-queue/print")
            self.assertEqual(status, 200)
            self.assertIn("Median days to finish", printed)
            self.assertIn("2.0", printed)
            status, raw = day.get(f"/batch/{batch_id}/rework-queue.csv")
            self.assertEqual(status, 200)
            rows = list(csv.DictReader(io.StringIO(raw)))
            self.assertEqual(len(rows), 4)
            self.assertEqual({r["median_days_to_finish"] for r in rows}, {"2.0"})
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
