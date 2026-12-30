"""Median recalled send-backs per actor beside the batch register.

Hand-calculated first: one labeler submits eleven tasks and every
one is sent back. Alpha5153 recalls three send-backs, Beta5153
recalls one, Gamma5153 recalls two, and one recall records no
actor, so the named counts are 3, 1 and 2, sorted 1/2/3, and the
median is the middle count 2.00 beside Recalled send-backs 7 on
the printed register and on every CSV row. Delta5153 then recalls
the remaining four, the counts become 1/2/3/4, and the even
median is (2+3)/2 = 2.50 beside Recalled send-backs 11. A batch
with no recall at all is undefined, never zero, and its CSV is
header only with the new column last.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.importers import parse_csv
from labelward.pages.recalled_send_backs_print import (
    median_recalled_send_backs_per_actor,
)
from labelward.store import Store
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def make_batch(store: Store, name: str, tasks: int) -> int:
    lines = "\n".join(f"t-{i},text {i}" for i in range(1, tasks + 1))
    result = parse_csv(f"id,text\n{lines}\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    return int(batch_id)


class RecalledMedianActorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.batch = make_batch(self.store, "Recalled median5153", 11)
        self.empty = make_batch(self.store, "Recalled empty5153", 1)
        sara, _ = self.store.add_labeler("Sara5153")
        outcome = self.store.assign_batch(self.batch, [sara["id"]], 0)
        self.assertEqual(outcome["created"], 11)
        self.assignments = sorted(
            (
                a
                for a in self.store.assignments_for_labeler(sara["id"])
                if a["batch_id"] == self.batch
            ),
            key=lambda a: a["external_id"],
        )
        for assignment in self.assignments:
            self.store.submit(
                assignment["id"],
                [{"label": "positive", "bbox": None, "coord": None}],
            )
            self.store.request_rework(assignment["id"], "fix it", "Lead5153")

    def tearDown(self) -> None:
        self.day.close()

    def recall(self, index: int, actor: str | None = None) -> None:
        assignment_id = self.assignments[index]["id"]
        if actor is None:
            self.assertTrue(self.store.recall_rework(assignment_id))
        else:
            self.assertTrue(self.store.recall_rework(assignment_id, actor))

    def test_median_beside_register_and_every_csv_row(self) -> None:
        for index in range(3):
            self.recall(index, "Alpha5153")
        self.recall(3, "Beta5153")
        for index in (4, 5):
            self.recall(index, "Gamma5153")
        self.recall(6)

        status, sheet = self.day.get(f"/batch/{self.batch}/recalled-send-backs/print")
        self.assertEqual(status, 200)
        self.assertIn("Recalled send-backs 7", sheet)
        self.assertIn("Median recalled send-backs per actor: 2.00", sheet)

        status, raw = self.day.get(f"/batch/{self.batch}/recalled-send-backs.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            ["detail", "recalled_by", "when", "median_recalled_send_backs_per_actor"],
        )
        self.assertEqual(len(rows), 1 + 7)
        self.assertEqual([row[3] for row in rows[1:]], ["2.00"] * 7)

        for index in range(7, 11):
            self.recall(index, "Delta5153")
        status, sheet = self.day.get(f"/batch/{self.batch}/recalled-send-backs/print")
        self.assertEqual(status, 200)
        self.assertIn("Recalled send-backs 11", sheet)
        self.assertIn("Median recalled send-backs per actor: 2.50", sheet)
        status, raw = self.day.get(f"/batch/{self.batch}/recalled-send-backs.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1 + 11)
        self.assertEqual([row[3] for row in rows[1:]], ["2.50"] * 11)

    def test_empty_batch_is_undefined_header_only(self) -> None:
        status, sheet = self.day.get(f"/batch/{self.empty}/recalled-send-backs/print")
        self.assertEqual(status, 200)
        self.assertIn("Recalled send-backs 0", sheet)
        self.assertIn("Median recalled send-backs per actor: undefined", sheet)
        status, raw = self.day.get(f"/batch/{self.empty}/recalled-send-backs.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows,
            [["detail", "recalled_by", "when", "median_recalled_send_backs_per_actor"]],
        )

    def test_helper_counts_named_actors_only(self) -> None:
        def events(*actors: str | None) -> list[dict[str, str | None]]:
            return [{"actor": actor} for actor in actors]

        self.assertIsNone(median_recalled_send_backs_per_actor(events()))
        self.assertIsNone(median_recalled_send_backs_per_actor(events(None, "  ")))
        self.assertEqual(
            median_recalled_send_backs_per_actor(events("A", "A", None)),
            Fraction(2),
        )
        self.assertEqual(
            median_recalled_send_backs_per_actor(events("A", "A", "B", "C", "C", "C")),
            Fraction(2),
        )
        self.assertEqual(
            median_recalled_send_backs_per_actor(events("A", "B", "B", "B", "B")),
            Fraction(5, 2),
        )


if __name__ == "__main__":
    unittest.main()
