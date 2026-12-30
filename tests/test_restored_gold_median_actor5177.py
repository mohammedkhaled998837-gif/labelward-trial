"""Median restored gold tasks per actor beside the batch register.

Hand-calculated first: ten gold tasks are withdrawn. Alpha5177
restores three, Beta5177 restores one, and Gamma5177 restores two,
so the named counts are 3, 1 and 2, sorted 1/2/3, and the median
is the middle count 2.00 beside Restored gold tasks 6 on the
printed register and on every CSV row. Delta5177 then restores the
remaining four, the counts become 1/2/3/4, and the even median is
(2+3)/2 = 2.50 beside Restored gold tasks 10. A batch with no
restore at all is undefined, never zero, and its CSV is header
only with the new column last.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.importers import parse_csv
from labelward.pages.restored_gold_print import median_restored_gold_per_actor
from labelward.store import Store
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def make_batch(store: Store, name: str) -> int:
    result = parse_csv("id,text\nt-1,one\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    assert batch_id is not None
    return int(batch_id)


class RestoredGoldMedianActorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.batch = make_batch(self.store, "Restored median5177")
        self.empty = make_batch(self.store, "Restored empty5177")
        self.gold_ids = []
        for index in range(1, 11):
            external_id = f"g-5177-{index}"
            gold_id = self.store.add_gold_task(
                self.batch,
                external_id,
                f"text {external_id}",
                "positive",
                "Lead5177",
            )
            self.gold_ids.append(gold_id)
            self.store.set_gold_status(
                self.batch,
                gold_id,
                "withdrawn",
                "Lead5177",
                "disputed for now",
            )

    def tearDown(self) -> None:
        self.day.close()

    def restore(self, index: int, actor: str) -> None:
        self.store.set_gold_status(
            self.batch,
            self.gold_ids[index],
            "active",
            actor,
            "expected answer confirmed",
        )

    def test_median_beside_register_and_every_csv_row(self) -> None:
        for index in range(3):
            self.restore(index, "Alpha5177")
        self.restore(3, "Beta5177")
        for index in (4, 5):
            self.restore(index, "Gamma5177")

        status, sheet = self.day.get(f"/batch/{self.batch}/restored-gold/print")
        self.assertEqual(status, 200)
        self.assertIn("Restored gold tasks 6", sheet)
        self.assertIn("Median restored gold tasks per actor: 2.00", sheet)

        status, raw = self.day.get(f"/batch/{self.batch}/restored-gold.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            ["detail", "restored_by", "when", "median_restored_gold_per_actor"],
        )
        self.assertEqual(len(rows), 1 + 6)
        self.assertEqual([row[3] for row in rows[1:]], ["2.00"] * 6)

        for index in range(6, 10):
            self.restore(index, "Delta5177")
        status, sheet = self.day.get(f"/batch/{self.batch}/restored-gold/print")
        self.assertEqual(status, 200)
        self.assertIn("Restored gold tasks 10", sheet)
        self.assertIn("Median restored gold tasks per actor: 2.50", sheet)
        status, raw = self.day.get(f"/batch/{self.batch}/restored-gold.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1 + 10)
        self.assertEqual([row[3] for row in rows[1:]], ["2.50"] * 10)

    def test_empty_batch_is_undefined_header_only(self) -> None:
        status, sheet = self.day.get(f"/batch/{self.empty}/restored-gold/print")
        self.assertEqual(status, 200)
        self.assertIn("Restored gold tasks 0", sheet)
        self.assertIn("Median restored gold tasks per actor: undefined", sheet)
        status, raw = self.day.get(f"/batch/{self.empty}/restored-gold.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows,
            [["detail", "restored_by", "when", "median_restored_gold_per_actor"]],
        )

    def test_helper_counts_named_actors_only(self) -> None:
        def events(*actors: str | None) -> list[dict[str, str | None]]:
            return [{"actor": actor} for actor in actors]

        self.assertIsNone(median_restored_gold_per_actor(events()))
        self.assertIsNone(median_restored_gold_per_actor(events(None, "  ")))
        self.assertEqual(
            median_restored_gold_per_actor(events("A", "A", None)),
            Fraction(2),
        )
        self.assertEqual(
            median_restored_gold_per_actor(events("A", "A", "B", "C", "C", "C")),
            Fraction(2),
        )
        self.assertEqual(
            median_restored_gold_per_actor(events("A", "B", "B", "B", "B")),
            Fraction(5, 2),
        )


if __name__ == "__main__":
    unittest.main()
