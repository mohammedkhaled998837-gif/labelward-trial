"""Median withdrawn labels per actor beside the batch register.

Hand-calculated first: one labeler submits eleven tasks.
Alpha5181 withdraws three submitted labels, Beta5181 withdraws
one, Gamma5181 withdraws two, and one withdrawal records no
actor, so the named counts are 3, 1 and 2, sorted 1/2/3, and the
median is the middle count 2.00 beside Withdrawn labels 7 on the
printed register and on every CSV row. Delta5181 then withdraws
the remaining four, the counts become 1/2/3/4, and the even
median is (2+3)/2 = 2.50 beside Withdrawn labels 11. A batch
with no withdrawal at all is undefined, never zero, and its CSV
is header only with the new column last.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.importers import parse_csv
from labelward.pages.withdrawn_labels_print import (
    median_withdrawn_labels_per_actor,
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


class WithdrawnLabelsMedianActorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.batch = make_batch(self.store, "Withdrawn median5181", 11)
        self.empty = make_batch(self.store, "Withdrawn empty5181", 1)
        sara, _ = self.store.add_labeler("Sara5181")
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

    def tearDown(self) -> None:
        self.day.close()

    def withdraw(self, index: int, actor: str | None = None) -> None:
        assignment_id = self.assignments[index]["id"]
        if actor is None:
            self.assertTrue(self.store.withdraw_label(assignment_id))
        else:
            self.assertTrue(self.store.withdraw_label(assignment_id, actor))

    def test_median_beside_register_and_every_csv_row(self) -> None:
        for index in range(3):
            self.withdraw(index, "Alpha5181")
        self.withdraw(3, "Beta5181")
        for index in (4, 5):
            self.withdraw(index, "Gamma5181")
        self.withdraw(6)

        status, sheet = self.day.get(f"/batch/{self.batch}/withdrawn-labels/print")
        self.assertEqual(status, 200)
        self.assertIn("Withdrawn labels 7", sheet)
        self.assertIn("Median withdrawn labels per actor: 2.00", sheet)

        status, raw = self.day.get(f"/batch/{self.batch}/withdrawn-labels.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            ["detail", "withdrawn_by", "when", "median_withdrawn_labels_per_actor"],
        )
        self.assertEqual(len(rows), 1 + 7)
        self.assertEqual([row[3] for row in rows[1:]], ["2.00"] * 7)

        for index in range(7, 11):
            self.withdraw(index, "Delta5181")
        status, sheet = self.day.get(f"/batch/{self.batch}/withdrawn-labels/print")
        self.assertEqual(status, 200)
        self.assertIn("Withdrawn labels 11", sheet)
        self.assertIn("Median withdrawn labels per actor: 2.50", sheet)
        status, raw = self.day.get(f"/batch/{self.batch}/withdrawn-labels.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1 + 11)
        self.assertEqual([row[3] for row in rows[1:]], ["2.50"] * 11)

    def test_empty_batch_is_undefined_header_only(self) -> None:
        status, sheet = self.day.get(f"/batch/{self.empty}/withdrawn-labels/print")
        self.assertEqual(status, 200)
        self.assertIn("Withdrawn labels 0", sheet)
        self.assertIn("Median withdrawn labels per actor: undefined", sheet)
        status, raw = self.day.get(f"/batch/{self.empty}/withdrawn-labels.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows,
            [["detail", "withdrawn_by", "when", "median_withdrawn_labels_per_actor"]],
        )

    def test_helper_counts_named_actors_only(self) -> None:
        def events(*actors: str | None) -> list[dict[str, str | None]]:
            return [{"actor": actor} for actor in actors]

        self.assertIsNone(median_withdrawn_labels_per_actor(events()))
        self.assertIsNone(median_withdrawn_labels_per_actor(events(None, "  ")))
        self.assertEqual(
            median_withdrawn_labels_per_actor(events("A", "A", None)),
            Fraction(2),
        )
        self.assertEqual(
            median_withdrawn_labels_per_actor(events("A", "A", "B", "C", "C", "C")),
            Fraction(2),
        )
        self.assertEqual(
            median_withdrawn_labels_per_actor(events("A", "B", "B", "B", "B")),
            Fraction(5, 2),
        )


if __name__ == "__main__":
    unittest.main()
