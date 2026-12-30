"""Printable sample draws register sheet and CSV per batch.

Hand-calculated first: 4 tasks, Sara and Omar both label all 4
positive (overlap 4, 8 assignments), so population 4 finals. Draw
sample A (size 2, seed 3901, confidence 95) by "=Lead <3901>",
draw sample B (size 3, seed 3902, confidence 90) by Mona3901,
then cancel A. The draws register carries 2, newest first: B
("size 3 seed 3902 confidence 90 population 4") before A
("size 2 seed 3901 confidence 95 population 4"); the cancelled
sample's draw stays listed with its declared seed. The companion
batch drew nothing: 0 named empty, CSV header only. Both read the
same list_events rows as the batch screen's event log, filtered to
review_sample_drawn.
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


class SampleDrawsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.main = make_batch(self.day, "Sample draws main")
        self.companion = make_batch(self.day, "Sample draws companion")
        sara, _ = self.store.add_labeler("Sara3901")
        omar, _ = self.store.add_labeler("Omar3901")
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
            self.store.draw_review_sample(self.main, "2", "3901", "95", "=Lead <3901>")[
                "id"
            ]
        )
        self.sample_b = int(
            self.store.draw_review_sample(self.main, "3", "3902", "90", "Mona3901")[
                "id"
            ]
        )
        self.store.set_review_sample_status(
            self.main, self.sample_a, "cancelled", "Mona3901", "superseded"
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
            if e["kind"] == "review_sample_drawn"
        ]
        self.assertEqual(len(events), 2)
        self.assertIn("seed 3902", events[0]["detail"])

        status, page = day.get(f"/batch/{self.main}/review-sample")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{self.main}/sample-draws/print", page)
        self.assertIn(f"/batch/{self.main}/sample-draws.csv", page)

        status, sheet = day.get(f"/batch/{self.main}/sample-draws/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable sample draws", sheet)
        self.assertIn("Sample draws 2", sheet)
        self.assertIn("Median sample draws per actor: 1.00", sheet)
        self.assertIn(
            f"sample {self.sample_b}: size 3 seed 3902 confidence 90 population 4",
            sheet,
        )
        self.assertIn(
            f"sample {self.sample_a}: size 2 seed 3901 confidence 95 population 4",
            sheet,
        )
        self.assertIn("=Lead &lt;3901&gt;", sheet)
        self.assertLess(sheet.index("seed 3902"), sheet.index("seed 3901"))
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)

        status, raw = day.get(f"/batch/{self.main}/sample-draws.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            ["detail", "drawn_by", "when", "median_sample_draws_per_actor"],
        )
        self.assertEqual(len(rows), 1 + 2)
        self.assertIn("seed 3902", rows[1][0])
        self.assertEqual(rows[1][1], "Mona3901")
        self.assertIn("seed 3901", rows[2][0])
        self.assertEqual(rows[2][1], "'=Lead <3901>")
        # One draw each by Mona3901 and Lead, so the median
        # draws per actor is (1+1)/2 = 1.00 on every row.
        self.assertEqual([r[-1] for r in rows[1:]], ["1.00", "1.00"])

    def test_empty_and_unknown(self) -> None:
        day = self.day
        status, sheet = day.get(f"/batch/{self.companion}/sample-draws/print")
        self.assertEqual(status, 200)
        self.assertIn("Sample draws 0", sheet)
        self.assertIn("No review sample has been drawn", sheet)
        status, raw = day.get(f"/batch/{self.companion}/sample-draws.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)
        for path in (
            "/batch/999999/sample-draws/print",
            "/batch/999999/sample-draws.csv",
        ):
            status, _ = day.get(path)
            self.assertEqual(status, 404, path)


if __name__ == "__main__":
    unittest.main()
