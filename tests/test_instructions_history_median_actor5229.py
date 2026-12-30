"""Median instruction-history events per actor in one batch.

Counts by hand first: Alpha5229 records 3 attach/detach events,
Beta5229 records 1 and Gamma5229 records 2; sorted 1/2/3, so
the median is 2.00 beside Instruction events 6. Adding
Delta5229 with 4 events gives counts 1/2/3/4 and the even
median (2+3)/2 = 2.50 beside Instruction events 10. A batch
with no instruction event is undefined, never zero.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.import_csv import parse_csv
from labelward.pages.instructions_history_print import (
    median_instruction_history_events_per_actor,
)
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class InstructionsHistoryMedianActorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        iset = self.store.create_instruction_set(
            "Tone 5229", LABELS, "Label the tone.", "Lead5229"
        )
        self.version_id = iset["versions"][0]["id"]
        self.main = self._batch("History median main")
        self.companion = self._batch("History median companion")
        self.store.attach_instructions(self.main, self.version_id, "Alpha5229")
        self.store.detach_instructions(self.main, "Beta5229", "wrong")
        self.store.attach_instructions(self.main, self.version_id, "Gamma5229")
        self.store.detach_instructions(self.main, "Alpha5229", "wrong")
        self.store.attach_instructions(self.main, self.version_id, "Alpha5229")
        self.store.detach_instructions(self.main, "Gamma5229", "wrong")

    def tearDown(self) -> None:
        self.day.close()

    def _batch(self, name: str) -> int:
        result = parse_csv("id,text\nt-1,one\nt-2,two\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        return batch_id

    def _rows(self, batch_id: int) -> list[list[str]]:
        status, raw = self.day.get(f"/batch/{batch_id}/instructions-history.csv")
        self.assertEqual(status, 200)
        return list(csv.reader(io.StringIO(raw)))

    def test_median_beside_counts_and_every_csv_row(self) -> None:
        status, sheet = self.day.get(f"/batch/{self.main}/instructions-history/print")
        self.assertEqual(status, 200)
        self.assertIn("Instruction events 6", sheet)
        self.assertIn("Median instruction-history events per actor: 2.00", sheet)
        rows = self._rows(self.main)
        self.assertEqual(
            rows[0],
            [
                "event",
                "detail",
                "by",
                "when",
                "median_instruction_history_events_per_actor",
            ],
        )
        self.assertEqual(len(rows), 1 + 6)
        self.assertEqual([row[-1] for row in rows[1:]], ["2.00"] * 6)

        self.store.attach_instructions(self.main, self.version_id, "Delta5229")
        self.store.detach_instructions(self.main, "Delta5229", "wrong")
        self.store.attach_instructions(self.main, self.version_id, "Delta5229")
        self.store.detach_instructions(self.main, "Delta5229", "wrong")
        status, sheet = self.day.get(f"/batch/{self.main}/instructions-history/print")
        self.assertEqual(status, 200)
        self.assertIn("Instruction events 10", sheet)
        self.assertIn("Median instruction-history events per actor: 2.50", sheet)
        rows = self._rows(self.main)
        self.assertEqual(len(rows), 1 + 10)
        self.assertEqual([row[-1] for row in rows[1:]], ["2.50"] * 10)

    def test_empty_batch_is_undefined_header_only(self) -> None:
        status, sheet = self.day.get(
            f"/batch/{self.companion}/instructions-history/print"
        )
        self.assertEqual(status, 200)
        self.assertIn("Instruction events 0", sheet)
        self.assertIn(
            "Median instruction-history events per actor: undefined",
            sheet,
        )
        rows = self._rows(self.companion)
        self.assertEqual(
            rows,
            [
                [
                    "event",
                    "detail",
                    "by",
                    "when",
                    "median_instruction_history_events_per_actor",
                ]
            ],
        )

    def test_helper_unrecorded_actor_outside(self) -> None:
        events = [
            {"actor": "Alpha5229"},
            {"actor": "Alpha5229"},
            {"actor": "Beta5229"},
            {"actor": None},
            {"actor": ""},
            {"actor": "   "},
        ]
        self.assertEqual(
            median_instruction_history_events_per_actor(events),
            Fraction(3, 2),
        )
        self.assertIsNone(
            median_instruction_history_events_per_actor([{"actor": None}])
        )


if __name__ == "__main__":
    unittest.main()
