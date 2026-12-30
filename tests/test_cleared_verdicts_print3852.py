"""Printable cleared review verdicts register sheet and CSV.

Hand-calculated first: 4 tasks, Sara and Omar both submit all 4 positive,
so the review population is 4 finals. Draw a sample of size 4,
seed 3852, confidence 95, drawn by Lead: all 4 tasks sampled.
Record verdicts correct on the first sampled task and error on the
second, then clear the first by "=Lead <3852>" and the second by
Mona3852. The register carries cleared verdicts 2, newest first:
Mona3852's clear before =Lead <3852>'s, detail "sample <id>" on
both. The companion batch cleared nothing: 0 named empty, CSV
header only. Both read the same list_events rows as the batch
screen's event log, filtered to review_verdict_cleared.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from labelward.store import Store
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def make_batch(store: Store, name: str) -> int:
    result = parse_csv("id,text\nt-1,one\nt-2,two\nt-3,three\nt-4,four\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    return int(batch_id)


class ClearedVerdictsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.main = make_batch(self.store, "Cleared main")
        self.companion = make_batch(self.store, "Cleared companion")
        sara, _ = self.store.add_labeler("Sara")
        omar, _ = self.store.add_labeler("Omar")
        self.store.assign_batch(self.main, [sara["id"], omar["id"]], 4)
        for labeler in (sara, omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                self.store.submit(assignment["id"], [{"label": "positive"}])
        self.assertEqual(self.store.review_population(self.main), 4)
        sample = self.store.draw_review_sample(self.main, "4", "3852", "95", "Lead")
        self.sample_id = sample["id"]
        detail = self.store.get_review_sample(self.sample_id)
        assert detail is not None
        items = detail["items"]
        self.assertEqual(len(items), 4)
        self.store.record_review_verdict(
            self.main,
            self.sample_id,
            items[0]["item_id"],
            "correct",
            "Lead",
            "",
        )
        self.store.record_review_verdict(
            self.main,
            self.sample_id,
            items[1]["item_id"],
            "error",
            "Lead",
            "",
        )
        self.store.clear_review_verdict(
            self.main, self.sample_id, items[0]["item_id"], "=Lead <3852>"
        )
        self.store.clear_review_verdict(
            self.main, self.sample_id, items[1]["item_id"], "Mona3852"
        )

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_register_newest_first(self) -> None:
        day = self.day
        events = [
            e
            for e in self.store.list_events(
                self.main, self.store.count_events(self.main)
            )
            if e["kind"] == "review_verdict_cleared"
        ]
        self.assertEqual(len(events), 2)
        self.assertEqual(events[0]["actor"], "Mona3852")
        self.assertEqual(events[0]["detail"], f"sample {self.sample_id}")

        status, page = day.get(f"/batch/{self.main}/review-sample")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{self.main}/cleared-verdicts/print", page)
        self.assertIn(f"/batch/{self.main}/cleared-verdicts.csv", page)

        status, sheet = day.get(f"/batch/{self.main}/cleared-verdicts/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable cleared review verdicts", sheet)
        self.assertIn("Cleared verdicts 2", sheet)
        self.assertIn(f"sample {self.sample_id}", sheet)
        self.assertIn("Mona3852", sheet)
        self.assertIn("=Lead &lt;3852&gt;", sheet)
        self.assertLess(sheet.index("Mona3852"), sheet.index("=Lead"))
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)

        status, raw = day.get(f"/batch/{self.main}/cleared-verdicts.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            ["detail", "cleared_by", "when", "median_cleared_verdicts_per_actor"],
        )
        self.assertEqual(len(rows), 1 + 2)
        self.assertEqual([r[-1] for r in rows[1:]], ["1.00", "1.00"])
        self.assertEqual(rows[1][0], f"sample {self.sample_id}")
        self.assertEqual(rows[1][1], "Mona3852")
        self.assertEqual(rows[2][0], f"sample {self.sample_id}")
        self.assertEqual(rows[2][1], "'=Lead <3852>")

    def test_empty_and_unknown(self) -> None:
        day = self.day
        status, sheet = day.get(f"/batch/{self.companion}/cleared-verdicts/print")
        self.assertEqual(status, 200)
        self.assertIn("Cleared verdicts 0", sheet)
        self.assertIn("No review verdict has been cleared", sheet)
        status, raw = day.get(f"/batch/{self.companion}/cleared-verdicts.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)
        for path in (
            "/batch/999999/cleared-verdicts/print",
            "/batch/999999/cleared-verdicts.csv",
        ):
            status, _ = day.get(path)
            self.assertEqual(status, 404, path)


if __name__ == "__main__":
    unittest.main()
