"""Printable gold tasks register and CSV for one batch.

Hand-calculated first: labels positive / negative / =neutral.
Gold g-3796a "=one <3796>" expected positive, g-3796b expected
negative, g-3796c expected =neutral; assigned to Sara and Omar
(6 assignments). Sara answers a positive (correct), b positive
(wrong), c =neutral (correct); Omar answers a negative (wrong).
Then c is withdrawn. The register lists all three as the gold
screen's Gold tasks section does: Gold tasks 3 = active 2 +
withdrawn 1; a assigned 2, answered 2, correct 1; b 2/1/0;
c 2/1/1 and named withdrawn; totals assigned 6, answered 4,
correct 2. The companion batch has no gold: Gold tasks 0 named,
CSV header only. Markup escaped on the sheet, CSV formula cells
escaped. Both read the same store.list_gold rows as the screen.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from labelward.store import Store
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "=neutral"]


def make_batch(store: Store, name: str) -> int:
    result = parse_csv("id,text\nt-1,one\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    assert batch_id is not None
    return int(batch_id)


class GoldTasksPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        for name in ("Sara", "Omar"):
            self.store.add_labeler(name)
        self.labelers = {e["name"]: e["id"] for e in self.store.list_labelers()}
        self.main = make_batch(self.store, "=Gold <3796>")
        self.companion = make_batch(self.store, "Gold companion")
        for ext, text, expected in (
            ("g-3796a", "=one <3796>", "positive"),
            ("g-3796b", "two", "negative"),
            ("g-3796c", "three", "=neutral"),
        ):
            self.store.add_gold_task(self.main, ext, text, expected, "QA lead")
        created = self.store.assign_gold(
            self.main, [self.labelers["Sara"], self.labelers["Omar"]], "QA lead"
        )
        self.assertEqual(created, 6)
        answers = {
            "Sara": {
                "g-3796a": "positive",
                "g-3796b": "positive",
                "g-3796c": "=neutral",
            },
            "Omar": {"g-3796a": "negative"},
        }
        for name, by_ext in answers.items():
            queue = {
                a["external_id"]: a
                for a in self.store.assignments_for_labeler(self.labelers[name])
            }
            for ext, label in by_ext.items():
                status, _, loc = self.day.post_form(
                    f"/assignment/{queue[ext]['id']}/submit", {"label": label}
                )
                self.assertEqual(status, 303, loc)
                self.assertNotIn("err=", loc or "")
        item_c = next(
            g["item_id"]
            for g in self.store.list_gold(self.main)
            if g["external_id"] == "g-3796c"
        )
        self.store.set_gold_status(
            self.main, item_c, "withdrawn", "QA lead", "answer disputed"
        )

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_register_same_rows_as_gold_screen(self) -> None:
        day = self.day
        gold = {g["external_id"]: g for g in self.store.list_gold(self.main)}
        self.assertEqual(len(gold), 3)
        self.assertEqual(
            (
                gold["g-3796a"]["assigned"],
                gold["g-3796a"]["answered"],
                gold["g-3796a"]["correct"],
            ),
            (2, 2, 1),
        )
        self.assertEqual(gold["g-3796c"]["status"], "withdrawn")

        status, page = day.get(f"/batch/{self.main}/gold")
        self.assertEqual(status, 200)
        self.assertIn("Gold tasks", page)
        self.assertIn(f"/batch/{self.main}/gold-tasks/print", page)
        self.assertIn(f"/batch/{self.main}/gold-tasks.csv", page)

        status, sheet = day.get(f"/batch/{self.main}/gold-tasks/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable gold tasks", sheet)
        for text in (
            "Gold tasks 3",
            "Active 2",
            "Withdrawn 1",
            "Assigned 6",
            "Answered 4",
            "Correct 2",
            "g-3796a",
            "=one &lt;3796&gt;",
            "g-3796c",
            "withdrawn",
        ):
            self.assertIn(text, sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)

        status, raw = day.get(f"/batch/{self.main}/gold-tasks.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            [
                "task",
                "text",
                "expected",
                "status",
                "assigned",
                "answered",
                "correct",
                "median_gold_answered_per_active_task",
                "median_answered_per_gold_task",
                "median_correct_per_gold_task",
                "median_assigned_per_gold_task",
            ],
        )
        self.assertEqual(len(rows), 1 + 3)
        by_task = {row[0]: row for row in rows[1:]}
        self.assertEqual(
            by_task["g-3796a"],
            [
                "g-3796a",
                "'=one <3796>",
                "positive",
                "active",
                "2",
                "2",
                "1",
                "1.50",
                "1.00",
                "1.00",
                "2.00",
            ],
        )
        self.assertEqual(
            by_task["g-3796b"],
            [
                "g-3796b",
                "two",
                "negative",
                "active",
                "2",
                "1",
                "0",
                "1.50",
                "1.00",
                "1.00",
                "2.00",
            ],
        )
        self.assertEqual(
            by_task["g-3796c"],
            [
                "g-3796c",
                "three",
                "'=neutral",
                "withdrawn",
                "2",
                "1",
                "1",
                "1.50",
                "1.00",
                "1.00",
                "2.00",
            ],
        )

    def test_no_gold_and_unknown(self) -> None:
        day = self.day
        status, sheet = day.get(f"/batch/{self.companion}/gold-tasks/print")
        self.assertEqual(status, 200)
        self.assertIn("Gold tasks 0", sheet)
        self.assertIn("No gold tasks", sheet)
        status, raw = day.get(f"/batch/{self.companion}/gold-tasks.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1)
        for suffix in ("gold-tasks/print", "gold-tasks.csv"):
            status, _ = day.get(f"/batch/999999/{suffix}")
            self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
