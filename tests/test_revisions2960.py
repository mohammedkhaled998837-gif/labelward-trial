"""Per-task answer revision timeline, hand-calculated first.

Labels positive/negative/neutral, tasks R1..R4, Sara+Omar.
R1: Sara positive, Omar negative, adjudicated positive by QA lead
    -> 3 events (2 answers + adjudication).
R2: Sara positive then changes to negative, Omar negative
    -> Sara has 2 versions (original positive, current negative),
    3 events, the one revised task.
R3: Sara neutral, Omar neutral -> 2 events.
R4: Sara positive only, accepted single by QA lead -> 2 events.
Totals: tasks 4, answer versions 8 (2+3+2+1), revised tasks 1,
adjudicated 1, accepted singles 1, final corrections 0,
excluded 0, events 10. CSV header + 10 rows.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral"]


def answer(label: str) -> list[dict[str, object]]:
    return [{"label": label, "bbox": None, "coord": None}]


class RevisionsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        sara, _ = self.store.add_labeler("Sara")
        omar, _ = self.store.add_labeler("Omar")
        lines = ["id,text"] + [f"R{i},message {i}" for i in range(1, 5)]
        result = parse_csv("\n".join(lines) + "\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "revisions-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        self.store.assign_batch(batch_id, [sara["id"], omar["id"]], 3)
        by_key = {}
        for labeler in (sara, omar):
            for a in self.store.assignments_for_labeler(labeler["id"]):
                by_key[(a["external_id"], labeler["name"])] = a
        self.by_key = by_key
        submit = self.store.submit
        submit(by_key[("R1", "Sara")]["id"], answer("positive"))
        submit(by_key[("R1", "Omar")]["id"], answer("negative"))
        submit(by_key[("R2", "Sara")]["id"], answer("positive"))
        submit(by_key[("R2", "Omar")]["id"], answer("negative"))
        submit(by_key[("R2", "Sara")]["id"], answer("negative"))
        submit(by_key[("R3", "Sara")]["id"], answer("neutral"))
        submit(by_key[("R3", "Omar")]["id"], answer("neutral"))
        # R4 got one assignment (overlap 3 of 4); whoever holds it
        # answers positive and the lead accepts the single.
        r4 = [(name, a) for (ext, name), a in by_key.items() if ext == "R4"]
        self.assertEqual(len(r4), 1)
        self.r4_labeler, r4_assignment = r4[0]
        submit(r4_assignment["id"], answer("positive"))
        items = {i["external_id"]: i for i in self.store.list_items(batch_id)}
        self.items = items
        self.store.adjudicate(
            items["R1"]["id"], answer("positive"), "Lead decision.", "QA lead"
        )
        self.store.accept_single(items["R4"]["id"], "QA lead", "Only labeler.")

    def tearDown(self) -> None:
        self.day.close()

    def test_timeline_counts_screen_and_csv(self) -> None:
        day, batch_id, store = self.day, self.batch_id, self.store
        _, batch_page = day.get(f"/batch/{batch_id}")
        self.assertIn(f"/batch/{batch_id}/revisions", batch_page)

        report = store.answer_revisions(batch_id)
        self.assertEqual(report["tasks"], 4)
        self.assertEqual(report["answer_versions"], 8)
        self.assertEqual(report["revised_tasks"], 1)
        self.assertEqual(report["adjudicated_tasks"], 1)
        self.assertEqual(report["accepted_singles"], 1)
        self.assertEqual(report["final_corrections"], 0)
        self.assertEqual(report["excluded_tasks"], 0)
        self.assertEqual(report["events"], 10)

        tasks = {t["external_id"]: t for t in report["rows"]}
        r1 = tasks["R1"]["events"]
        self.assertEqual(
            [(e["kind"], e["actor"], e["label"]) for e in r1],
            [
                ("answer", "Sara", "positive"),
                ("answer", "Omar", "negative"),
                ("adjudication", "QA lead", "positive"),
            ],
        )
        self.assertEqual(tasks["R1"]["final_label"], "positive")
        self.assertEqual(tasks["R1"]["final_provenance"], "adjudicated")

        r2 = tasks["R2"]["events"]
        sara_r2 = [e for e in r2 if e["actor"] == "Sara"]
        self.assertEqual(
            [(e["label"], e["standing"]) for e in sara_r2],
            [("positive", "original"), ("negative", "current")],
        )
        self.assertTrue(tasks["R2"]["revised"])
        self.assertEqual(tasks["R2"]["final_label"], "negative")

        r4 = tasks["R4"]["events"]
        self.assertEqual(
            [(e["kind"], e["actor"]) for e in r4],
            [("answer", self.r4_labeler), ("accepted_single", "QA lead")],
        )
        for task in report["rows"]:
            times = [e["at"] for e in task["events"]]
            self.assertEqual(times, sorted(times))
            self.assertTrue(all(times))

        status, page = day.get(f"/batch/{batch_id}/revisions")
        self.assertEqual(status, 200)
        self.assertIn("Answer revisions", page)
        self.assertIn("R2", page)
        self.assertIn("original", page)
        self.assertIn(f"/batch/{batch_id}/revisions.csv", page)

        status, raw, _ = day.request("GET", f"/batch/{batch_id}/revisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual(len(rows), 10)
        r2_sara = [r for r in rows if r["external_id"] == "R2" and r["actor"] == "Sara"]
        self.assertEqual(
            [(r["label"], r["standing"]) for r in r2_sara],
            [("positive", "original"), ("negative", "current")],
        )
        adj = [r for r in rows if r["kind"] == "adjudication"]
        self.assertEqual(len(adj), 1)
        self.assertEqual(adj[0]["actor"], "QA lead")
        self.assertEqual(adj[0]["detail"], "Lead decision.")

    def test_unknown_batch_refused(self) -> None:
        status, _, _ = self.day.request("GET", "/batch/999999/revisions.csv")
        self.assertEqual(status, 400)


if __name__ == "__main__":
    unittest.main()
