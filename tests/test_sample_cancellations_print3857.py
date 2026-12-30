"""Printable sample cancellations and restorations register + CSV.

Hand-calculated first: 4 tasks, Sara and Omar both label all 4 positive
(overlap 4, 8 assignments), so population 4 finals. Draw sample A (size 2, seed 3857,
95) and sample B (size 2, seed 3858, 95), both by Lead. Cancel A by
"=Lead <3857>" with reason "=wrong <3857> seed", restore A by
Mona3857, then cancel B by Omar3857 with reason "superseded".
Restoring clears the cancellation fields on the sample row, so the
register is the paper trace: 3 entries = cancelled 2 + restored 1,
newest first — B cancelled before A restored before A cancelled.
The companion batch cancelled nothing: 0 named empty, CSV header
only. Both read the same list_events rows as the batch screen's
event log, filtered to the two sample-status kinds.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def make_batch(day: HttpDay, name: str) -> int:
    result = parse_csv("id,text\nt-1,one\nt-2,two\nt-3,three\nt-4,four\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = day.store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    return int(batch_id)


class SampleCancellationsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.main = make_batch(self.day, "Sample cancellations main")
        self.companion = make_batch(self.day, "Sample cancellations companion")
        sara, _ = self.store.add_labeler("Sara3857")
        omar, _ = self.store.add_labeler("Omar3857")
        outcome = self.store.assign_batch(self.main, [sara["id"], omar["id"]], 4)
        self.assertEqual(outcome["created"], 8)
        for labeler in (sara, omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                if assignment["batch_id"] == self.main:
                    self.store.submit(
                        assignment["id"],
                        [{"label": "positive", "bbox": None, "coord": None}],
                    )
        self.sample_a = int(
            self.store.draw_review_sample(self.main, "2", "3857", "95", "Lead")["id"]
        )
        self.sample_b = int(
            self.store.draw_review_sample(self.main, "2", "3858", "95", "Lead")["id"]
        )
        self.store.set_review_sample_status(
            self.main, self.sample_a, "cancelled", "=Lead <3857>", "=wrong <3857> seed"
        )
        self.store.set_review_sample_status(
            self.main, self.sample_a, "active", "Mona3857", ""
        )
        self.store.set_review_sample_status(
            self.main, self.sample_b, "cancelled", "Omar3857", "superseded"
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
            if e["kind"] in ("review_sample_cancelled", "review_sample_restored")
        ]
        self.assertEqual(len(events), 3)
        self.assertEqual(events[0]["actor"], "Omar3857")

        status, page = day.get(f"/batch/{self.main}/review-sample")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{self.main}/sample-cancellations/print", page)
        self.assertIn(f"/batch/{self.main}/sample-cancellations.csv", page)

        status, sheet = day.get(f"/batch/{self.main}/sample-cancellations/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable sample cancellations and restorations", sheet)
        self.assertIn("Sample cancellations and restorations 3", sheet)
        self.assertIn("Cancelled 2", sheet)
        self.assertIn("Restored 1", sheet)
        self.assertIn(
            "Median sample cancellation and restoration decisions per actor: 1.00",
            sheet,
        )
        self.assertIn(f"sample {self.sample_b}: superseded", sheet)
        self.assertIn("Omar3857", sheet)
        self.assertIn("Mona3857", sheet)
        self.assertIn("=Lead &lt;3857&gt;", sheet)
        self.assertIn("=wrong &lt;3857&gt; seed", sheet)
        self.assertLess(sheet.index("Omar3857"), sheet.index("Mona3857"))
        self.assertLess(sheet.index("Mona3857"), sheet.index("=Lead &lt;3857&gt;"))
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)

        status, raw = day.get(f"/batch/{self.main}/sample-cancellations.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            [
                "action",
                "detail",
                "by",
                "when",
                "median_sample_cancellation_decisions_per_actor",
            ],
        )
        self.assertEqual(len(rows), 1 + 3)
        self.assertEqual([r[4] for r in rows[1:]], ["1.00"] * 3)
        self.assertEqual(
            [r[0] for r in rows[1:]], ["cancelled", "restored", "cancelled"]
        )
        self.assertEqual(
            [r[2] for r in rows[1:]], ["Omar3857", "Mona3857", "'=Lead <3857>"]
        )
        self.assertEqual(rows[3][1], f"sample {self.sample_a}: =wrong <3857> seed")

    def test_empty_and_unknown(self) -> None:
        day = self.day
        status, sheet = day.get(f"/batch/{self.companion}/sample-cancellations/print")
        self.assertEqual(status, 200)
        self.assertIn("Sample cancellations and restorations 0", sheet)
        self.assertIn("No review sample has been cancelled", sheet)
        status, raw = day.get(f"/batch/{self.companion}/sample-cancellations.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)
        for path in (
            "/batch/999999/sample-cancellations/print",
            "/batch/999999/sample-cancellations.csv",
        ):
            status, _ = day.get(path)
            self.assertEqual(status, 404, path)


if __name__ == "__main__":
    unittest.main()
