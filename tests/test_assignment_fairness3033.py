"""Assignment load fairness vs target shares the leader enters.

Hand-calculated first (sheet 3033). The batch holds 27 tasks, all
first assigned to Sara, then reassigned so standing assignments
are Sara 10, Omar 6, =Mona 4, Karl 5 = 25. One further task is
excluded (its assignment stays out) and one assignment is seeded
cancelled, the state an imported cancelled annotation leaves
(named beside the total, never counted as load).
Actual shares of 25: Sara 40.0000%, Omar 24.0000%, =Mona
16.0000%, Karl 20.0000%.
Targets the leader enters: Sara=50, Omar=30, =Mona=20, Nadia=0
(sum 100). Expected counts of 25: 12.5000, 7.5000, 5.0000,
0.0000. Delta counts: -2.5000, -1.5000, -1.0000, 0.0000. Delta
percentage points: -10.0000, -6.0000, -4.0000, 0.0000.
Karl has assignments but no target line; Nadia has a target but
no assignments; both stay visible. No targets: the screen shows
actual shares and asks, the CSV refuses. Targets summing to
other than 100, a repeated labeler, and a target naming nobody
on the roster are refused by name.
"""

import csv
import io
import unittest
import urllib.parse

from labelward.import_csv import parse_csv
from labelward.store_common import StoreError
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]
TARGETS = "Sara=50\nOmar=30\n=Mona=20\nNadia=0"


class AssignmentFairnessTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.sara, _ = self.store.add_labeler("Sara")
        self.omar, _ = self.store.add_labeler("Omar")
        self.mona, _ = self.store.add_labeler("=Mona")
        self.karl, _ = self.store.add_labeler("Karl")
        self.store.add_labeler("Nadia")
        lines = ["id,text"] + [f"t-{i},message {i}" for i in range(27)]
        result = parse_csv("\n".join(lines) + "\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "fairness-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        self.store.assign_batch(batch_id, [self.sara["id"]], 0)
        mine = self.store.assignments_for_labeler(self.sara["id"])
        self.assertEqual(len(mine), 27)
        # Standing: Sara keeps 10; Omar 6, =Mona 4, Karl 5.
        for assignment in mine[10:16]:
            self.store.reassign_assignment(assignment["id"], self.omar["id"])
        for assignment in mine[16:20]:
            self.store.reassign_assignment(assignment["id"], self.mona["id"])
        for assignment in mine[20:25]:
            self.store.reassign_assignment(assignment["id"], self.karl["id"])
        # One excluded task and one cancelled assignment stay out.
        self.store.exclude_item(mine[25]["item_id"], "duplicate source", "QA lead")
        with self.store.db:
            self.store.db.execute(
                "UPDATE assignments SET status = 'cancelled' WHERE id = ?",
                (mine[26]["id"],),
            )

    def tearDown(self) -> None:
        self.day.close()

    def test_shares_targets_screen_and_csv(self) -> None:
        store, day = self.store, self.day
        report = store.assignment_fairness(self.batch_id, TARGETS)
        self.assertEqual(report["standing_total"], 25)
        self.assertEqual(report["cancelled_assignments"], 1)
        self.assertTrue(report["targets_entered"])
        rows = {r["labeler"]: r for r in report["rows"]}
        self.assertEqual(
            {name: r["assigned"] for name, r in rows.items()},
            {"Sara": 10, "Omar": 6, "=Mona": 4, "Karl": 5, "Nadia": 0},
        )
        for name, share, expected, delta, points in (
            ("Sara", "40.0000", "12.5000", "-2.5000", "-10.0000"),
            ("Omar", "24.0000", "7.5000", "-1.5000", "-6.0000"),
            ("=Mona", "16.0000", "5.0000", "-1.0000", "-4.0000"),
            ("Nadia", "0.0000", "0.0000", "0.0000", "0.0000"),
        ):
            row = rows[name]
            self.assertEqual(f"{row['actual_share_percent']:.4f}", share)
            self.assertEqual(f"{row['expected_count']:.4f}", expected)
            self.assertEqual(f"{row['delta_count']:.4f}", delta)
            self.assertEqual(f"{row['delta_percent_points']:.4f}", points)
        self.assertEqual(f"{rows['Karl']['actual_share_percent']:.4f}", "20.0000")
        self.assertIsNone(rows["Karl"]["target_percent"])
        self.assertIsNone(rows["Karl"]["expected_count"])
        self.assertIsNone(rows["Karl"]["delta_count"])

        query = urllib.parse.urlencode({"targets": TARGETS})
        status, page = day.get(f"/batch/{self.batch_id}/assignment-fairness?{query}")
        self.assertEqual(status, 200)
        for text in ("Sara", "40.0000", "-10.0000", "Karl", "Nadia", "25"):
            self.assertIn(text, page)

        status, raw, _ = day.request(
            "GET", f"/batch/{self.batch_id}/assignment-fairness.csv?{query}"
        )
        self.assertEqual(status, 200)
        rows_csv = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
        self.assertEqual(
            rows_csv[0],
            [
                "labeler",
                "standing_assignments",
                "assigned",
                "actual_share_percent",
                "target_percent",
                "expected_count",
                "delta_count",
                "delta_percent_points",
                "herfindahl",
                "effective_labelers",
                "gini",
                "theil_t",
                "theil_l",
                "hoover_index",
                "coefficient_of_variation",
                "atkinson_index",
                "jain_fairness_index",
                "busiest_to_least_ratio",
                "median_assigned",
                "total_variation_percent_points",
            ],
        )
        self.assertIn(
            [
                "Sara",
                "25",
                "10",
                "40.0000",
                "50",
                "12.5000",
                "-2.5000",
                "-10.0000",
                "0.2832",
                "3.5311",
                "0.3520",
                "0.2853",
                "undefined",
                "0.2400",
                "0.6450",
                "1.0000",
                "0.7062",
                "undefined",
                "5.0000",
                "undefined",
            ],
            rows_csv,
        )
        self.assertIn(
            [
                "'=Mona",
                "25",
                "4",
                "16.0000",
                "20",
                "5.0000",
                "-1.0000",
                "-4.0000",
                "0.2832",
                "3.5311",
                "0.3520",
                "0.2853",
                "undefined",
                "0.2400",
                "0.6450",
                "1.0000",
                "0.7062",
                "undefined",
                "5.0000",
                "undefined",
            ],
            rows_csv,
        )
        self.assertIn(
            [
                "Karl",
                "25",
                "5",
                "20.0000",
                "",
                "",
                "",
                "",
                "0.2832",
                "3.5311",
                "0.3520",
                "0.2853",
                "undefined",
                "0.2400",
                "0.6450",
                "1.0000",
                "0.7062",
                "undefined",
                "5.0000",
                "undefined",
            ],
            rows_csv,
        )

    def test_targets_must_be_entered_and_valid(self) -> None:
        status, page = self.day.get(f"/batch/{self.batch_id}/assignment-fairness")
        self.assertEqual(status, 200)
        self.assertIn("no default", page)
        self.assertIn("40.0000", page)
        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_id}/assignment-fairness.csv"
        )
        self.assertEqual(status, 400)
        self.assertIn("target", raw.decode())
        for bad, named in (
            ("Sara=50\nOmar=30", "100"),
            ("Sara=50\nsara=50", "twice"),
            ("Sara=50\nZoe=50", "Zoe"),
            ("Sara=fifty\nOmar=50", "Sara"),
            ("Sara=150\nOmar=-50", "Sara"),
        ):
            with self.assertRaises(StoreError) as ctx:
                self.store.assignment_fairness(self.batch_id, bad)
            self.assertIn(named, str(ctx.exception))
        status, raw, _ = self.day.request(
            "GET",
            f"/batch/{self.batch_id}/assignment-fairness.csv?"
            + urllib.parse.urlencode({"targets": "Sara=50\nOmar=30"}),
        )
        self.assertEqual(status, 400)


if __name__ == "__main__":
    unittest.main()
