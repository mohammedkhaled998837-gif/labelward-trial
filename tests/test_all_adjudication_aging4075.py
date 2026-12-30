"""Printable adjudication aging register across batches.

Hand-calculated first: Alpha4075 2 tasks double-labeled,
Sara4075 positive / Omar4075 negative on both, known since
t-1 2026-12-25 and t-2 2026-12-28. Beta4075 1 task, Dana4075
positive / Karim4075 negative, known 2026-12-27. Gamma4075 no
disagreement, absent. As-of 2027-01-04, maximum wait 8 days:
ages Alpha t-1 10 (over by 2), Beta t-1 8 (within), Alpha t-2 7
(within); oldest first Alpha t-1, Beta t-1, Alpha t-2;
Blocking 3, Batches 2, Future-dated 0, Within 2, Over 1, share
within 66.67%, oldest 10, median 8.00, mean 8.33. CSV header
+ 3 with as-of on every row, formula cells escaped. Empty with
an as-of: Blocking 0 named, ages undefined, CSV header only.
No as-of: print and CSV refuse by name, nothing aged. As-of
2026-12-26: ages 1, -1, -2, future-dated 2 named, never
clamped. Both read the same per-batch adjudication_aging rows.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from labelward.store import Store
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def make_batch(store: Store, name: str, texts: list[str]) -> int:
    lines = "\n".join(f"t-{i},{text}" for i, text in enumerate(texts, 1))
    result = parse_csv(f"id,text\n{lines}\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    return int(batch_id)


class AllAdjudicationAging4075Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def disagree(
        self,
        batch_id: int,
        first: str,
        second: str,
        known_at: dict[str, str],
    ) -> None:
        first_row, _ = self.store.add_labeler(first)
        second_row, _ = self.store.add_labeler(second)
        items = self.store.list_items(batch_id)
        self.store.assign_batch(
            batch_id, [first_row["id"], second_row["id"]], len(items)
        )
        for labeler, label in ((first_row, "positive"), (second_row, "negative")):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                if assignment["batch_id"] == batch_id:
                    self.store.submit(assignment["id"], [{"label": label}])
        for item in items:
            self.store.db.execute(
                "UPDATE submissions SET submitted_at = ? WHERE item_id = ?",
                (known_at[item["external_id"]], item["id"]),
            )
        self.store.db.commit()

    def test_register_across_batches_and_empty(self) -> None:
        day = self.day
        status, sheet = day.get("/all-adjudication-aging/print?as_of=2027-01-04")
        self.assertEqual(status, 200)
        self.assertIn("Printable adjudication aging across batches", sheet)
        self.assertIn("Blocking 0", sheet)
        self.assertIn("undefined", sheet)
        self.assertIn("No disagreement is blocking", sheet)
        status, raw = day.get("/all-adjudication-aging.csv?as_of=2027-01-04")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)
        for path in ("/all-adjudication-aging/print", "/all-adjudication-aging.csv"):
            status, raw_bytes, _ = day.request("GET", path)
            self.assertEqual(status, 400, path)
            self.assertIn("as-of", raw_bytes.decode().lower())

        alpha = make_batch(self.store, "Alpha4075", ["=alpha <4075> one", "alpha two"])
        beta = make_batch(self.store, "Beta4075", ["beta one"])
        make_batch(self.store, "Gamma4075", ["gamma one"])
        self.disagree(
            alpha,
            "Sara4075",
            "Omar4075",
            {"t-1": "2026-12-25T09:00:00", "t-2": "2026-12-28T09:00:00"},
        )
        self.disagree(beta, "Dana4075", "Karim4075", {"t-1": "2026-12-27T09:00:00"})

        status, page = day.get(
            f"/batch/{alpha}/adjudication-aging?as_of=2027-01-04&max_wait_days=8"
        )
        self.assertEqual(status, 200)
        self.assertIn(
            "/all-adjudication-aging/print?as_of=2027-01-04&max_wait_days=8",
            page,
        )
        self.assertIn(
            "/all-adjudication-aging.csv?as_of=2027-01-04&max_wait_days=8",
            page,
        )

        status, sheet = day.get(
            "/all-adjudication-aging/print?as_of=2027-01-04&max_wait_days=8"
        )
        self.assertEqual(status, 200)
        self.assertIn("Blocking 3", sheet)
        self.assertIn("Batches 2", sheet)
        self.assertIn("Future-dated 0", sheet)
        self.assertIn("Within 2", sheet)
        self.assertIn("Over 1", sheet)
        self.assertIn("66.67%", sheet)
        self.assertIn("oldest age 10", sheet)
        self.assertIn("median age 8.00", sheet)
        self.assertIn("mean age 8.33", sheet)
        self.assertIn("Alpha4075", sheet)
        self.assertIn("Beta4075", sheet)
        self.assertNotIn("Gamma4075", sheet)
        self.assertIn("=alpha &lt;4075&gt; one", sheet)
        self.assertLess(sheet.index("Alpha4075"), sheet.index("Beta4075"))
        self.assertLess(sheet.index("Beta4075"), sheet.rindex("Alpha4075"))
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by / date", sheet)
        self.assertIn("Reviewed by / date", sheet)

        status, raw = day.get(
            "/all-adjudication-aging.csv?as_of=2027-01-04&max_wait_days=8"
        )
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            [
                "rank",
                "batch",
                "task",
                "as_of",
                "blocking_count",
                "disagreement_since",
                "age_days",
                "max_wait_days",
                "verdict",
                "days_over",
                "within_count",
                "over_count",
                "percent_within",
                "age_q1_days",
                "age_q3_days",
                "age_iqr_days",
                "age_mad_days",
                "age_range_days",
                "label_pair",
                "answers",
                "content",
                "median_all_blocking_per_batch",
            ],
        )
        self.assertEqual(len(rows), 1 + 3)
        # Alpha4075 blocks 2 and Beta4075 blocks 1, so the median
        # blocking count per named batch is (1+2)/2 = 1.50.
        self.assertTrue(all(r[-1] == "1.50" for r in rows[1:]))
        self.assertEqual(
            [(r[1], r[2], r[6]) for r in rows[1:]],
            [
                ("Alpha4075", "t-1", "10"),
                ("Beta4075", "t-1", "8"),
                ("Alpha4075", "t-2", "7"),
            ],
        )
        self.assertTrue(all(r[3] == "2027-01-04" for r in rows[1:]))
        self.assertEqual(
            [r[8] for r in rows[1:]],
            ["over maximum", "within maximum", "within maximum"],
        )
        self.assertEqual(rows[1][9], "2")
        flat = [cell for row in rows for cell in row]
        self.assertIn("'=alpha <4075> one", flat)

        status, sheet = day.get(
            "/all-adjudication-aging/print?as_of=2026-12-26&max_wait_days=8"
        )
        self.assertEqual(status, 200)
        self.assertIn("Blocking 3", sheet)
        self.assertIn("Future-dated 2", sheet)
        self.assertIn("future-dated", sheet)


if __name__ == "__main__":
    unittest.main()
