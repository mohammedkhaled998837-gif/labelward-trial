"""Printable previous-answers register sheet and CSV.

Hand-calculated first: 4 tasks, overlap 4. "=Lead <3900>" answers
t-0 positive, replaces it with negative (previous positive
archived); Omar3900 answers t-1 negative, replaces it with
positive (previous negative); "=Lead <3900>" replaces t-0 negative
with positive (previous negative). The register carries previous
answers 3, newest first: t-0 negative by =Lead <3900>, t-1
negative by Omar3900, t-0 positive by =Lead <3900>, every note
"replaced by a new submission". The companion batch replaced
nothing: 0 named empty, CSV header only. Both read the same
submission_history rows submit() archives.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from labelward.store import Store
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def make_batch(store: Store, name: str) -> int:
    result = parse_csv("id,text\nt-0,one\nt-1,two\nt-2,three\nt-3,four\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    return int(batch_id)


class PreviousAnswersPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.main = make_batch(self.store, "Previous main")
        self.companion = make_batch(self.store, "Previous companion")
        lead, _ = self.store.add_labeler("=Lead <3900>")
        omar, _ = self.store.add_labeler("Omar3900")
        self.store.assign_batch(self.main, [lead["id"], omar["id"]], 4)
        by_task = {}
        for labeler in (lead, omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                by_task[(labeler["name"], assignment["external_id"])] = assignment["id"]
        self.store.submit(by_task[("=Lead <3900>", "t-0")], [{"label": "positive"}])
        self.store.submit(by_task[("=Lead <3900>", "t-0")], [{"label": "negative"}])
        self.store.submit(by_task[("Omar3900", "t-1")], [{"label": "negative"}])
        self.store.submit(by_task[("Omar3900", "t-1")], [{"label": "positive"}])
        self.store.submit(by_task[("=Lead <3900>", "t-0")], [{"label": "positive"}])

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_register_newest_first(self) -> None:
        day = self.day
        status, page = day.get(f"/batch/{self.main}")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{self.main}/previous-answers/print", page)
        self.assertIn(f"/batch/{self.main}/previous-answers.csv", page)

        status, sheet = day.get(f"/batch/{self.main}/previous-answers/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable previous answers", sheet)
        self.assertIn("Previous answers 3", sheet)
        # By hand: =Lead <3900> has 2 previous answers, Omar3900
        # has 1; sorted 1/2, median (1+2)/2 = 1.50.
        self.assertIn("Median previous answers per labeler: 1.50", sheet)
        self.assertIn("=Lead &lt;3900&gt;", sheet)
        self.assertIn("replaced by a new submission", sheet)
        self.assertLess(sheet.index("Omar3900"), sheet.rindex("=Lead"))
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)

        status, raw = day.get(f"/batch/{self.main}/previous-answers.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            [
                "task",
                "labeler",
                "previous_answer",
                "note",
                "submitted",
                "replaced",
                "median_previous_answers_per_labeler",
            ],
        )
        self.assertEqual(len(rows), 1 + 3)
        self.assertEqual(
            rows[1][:4],
            ["t-0", "'=Lead <3900>", "negative", "replaced by a new submission"],
        )
        self.assertEqual(
            rows[2][:4], ["t-1", "Omar3900", "negative", "replaced by a new submission"]
        )
        self.assertEqual(
            rows[3][:4],
            ["t-0", "'=Lead <3900>", "positive", "replaced by a new submission"],
        )
        self.assertEqual([row[6] for row in rows[1:]], ["1.50"] * 3)

    def test_empty_and_unknown(self) -> None:
        day = self.day
        status, sheet = day.get(f"/batch/{self.companion}/previous-answers/print")
        self.assertEqual(status, 200)
        self.assertIn("Previous answers 0", sheet)
        self.assertIn("Median previous answers per labeler: undefined", sheet)
        self.assertIn("No previous answer", sheet)
        status, raw = day.get(f"/batch/{self.companion}/previous-answers.csv")
        self.assertEqual(status, 200)
        self.assertEqual(
            list(csv.reader(io.StringIO(raw))),
            [
                [
                    "task",
                    "labeler",
                    "previous_answer",
                    "note",
                    "submitted",
                    "replaced",
                    "median_previous_answers_per_labeler",
                ]
            ],
        )
        for suffix in ("previous-answers/print", "previous-answers.csv"):
            status, _body = day.get(f"/batch/999999/{suffix}")
            self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
