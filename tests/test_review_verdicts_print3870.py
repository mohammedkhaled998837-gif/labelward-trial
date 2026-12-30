"""Printable review verdicts register sheet and CSV.

Hand-calculated first: 4 tasks, Sara and Omar both submit all 4
positive, so the review population is 4 finals. Draw a sample of
size 4, seed 3870, confidence 95, drawn by Lead: all 4 tasks
sampled. Record verdicts correct by "=Lead <3870>" on the first
sampled task, error by Mona3870 on the second, correct by
Omar3870 on the third, then clear Mona3870's verdict (the clear
has its own register; the recorded verdict stays). The register
carries review verdicts 3, newest first: Omar3870, Mona3870,
=Lead <3870>, details "sample <id>: correct", "sample <id>:
error", "sample <id>: correct". The companion batch recorded no
verdict: 0 named empty, CSV header only. Both read the same
list_events rows as the batch screen's event log, filtered to
review_verdict.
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


class ReviewVerdictsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.main = make_batch(self.store, "Verdicts main")
        self.companion = make_batch(self.store, "Verdicts companion")
        sara, _ = self.store.add_labeler("Sara")
        omar, _ = self.store.add_labeler("Omar")
        self.store.assign_batch(self.main, [sara["id"], omar["id"]], 4)
        for labeler in (sara, omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                self.store.submit(assignment["id"], [{"label": "positive"}])
        self.assertEqual(self.store.review_population(self.main), 4)
        sample = self.store.draw_review_sample(self.main, "4", "3870", "95", "Lead")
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
            "=Lead <3870>",
            "",
        )
        self.store.record_review_verdict(
            self.main,
            self.sample_id,
            items[1]["item_id"],
            "error",
            "Mona3870",
            "",
        )
        self.store.record_review_verdict(
            self.main,
            self.sample_id,
            items[2]["item_id"],
            "correct",
            "Omar3870",
            "",
        )
        self.store.clear_review_verdict(
            self.main, self.sample_id, items[1]["item_id"], "Lead"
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
            if e["kind"] == "review_verdict"
        ]
        self.assertEqual(len(events), 3)
        self.assertEqual(events[0]["actor"], "Omar3870")
        self.assertEqual(events[0]["detail"], f"sample {self.sample_id}: correct")
        self.assertEqual(events[1]["actor"], "Mona3870")
        self.assertEqual(events[1]["detail"], f"sample {self.sample_id}: error")
        self.assertEqual(events[2]["actor"], "=Lead <3870>")

        status, page = day.get(f"/batch/{self.main}/review-sample")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{self.main}/review-verdicts/print", page)
        self.assertIn(f"/batch/{self.main}/review-verdicts.csv", page)

        status, sheet = day.get(f"/batch/{self.main}/review-verdicts/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable review verdicts", sheet)
        self.assertIn("Review verdicts 3", sheet)
        self.assertIn(f"sample {self.sample_id}: error", sheet)
        self.assertIn("Mona3870", sheet)
        self.assertIn("=Lead &lt;3870&gt;", sheet)
        self.assertLess(sheet.index("Omar3870"), sheet.index("Mona3870"))
        self.assertLess(sheet.index("Mona3870"), sheet.index("=Lead"))
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)

        status, raw = day.get(f"/batch/{self.main}/review-verdicts.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            ["detail", "reviewed_by", "when", "median_review_verdicts_per_actor"],
        )
        self.assertEqual(len(rows), 1 + 3)
        # Three named actors with one verdict each, by hand: the
        # middle count is 1, so every row carries 1.00.
        self.assertEqual([row[3] for row in rows[1:]], ["1.00"] * 3)
        self.assertEqual(rows[1][0], f"sample {self.sample_id}: correct")
        self.assertEqual(rows[1][1], "Omar3870")
        self.assertEqual(rows[2][0], f"sample {self.sample_id}: error")
        self.assertEqual(rows[2][1], "Mona3870")
        self.assertEqual(rows[3][1], "'=Lead <3870>")

    def test_empty_and_unknown(self) -> None:
        day = self.day
        status, sheet = day.get(f"/batch/{self.companion}/review-verdicts/print")
        self.assertEqual(status, 200)
        self.assertIn("Review verdicts 0", sheet)
        self.assertIn("No review verdict has been recorded", sheet)
        status, raw = day.get(f"/batch/{self.companion}/review-verdicts.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)
        for path in (
            "/batch/999999/review-verdicts/print",
            "/batch/999999/review-verdicts.csv",
        ):
            status, _ = day.get(path)
            self.assertEqual(status, 404, path)


if __name__ == "__main__":
    unittest.main()
