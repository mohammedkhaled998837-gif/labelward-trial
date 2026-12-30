"""Median instruction-attachment decisions per actor across batches.

Hand-calculated first: Lead5293 records 3 attach/detach decisions
across two batches, Dana5293 records 2 and Mona5293 records 1, so
the per-actor counts sort to 1/2/3 and the median is 2.00 beside
Decisions 6 on the printable register and every CSV row. Adding
Delta5293 with 4 decisions makes the counts 1/2/3/4 and the even
median (2 + 3) / 2 = 2.50 beside Decisions 10. A decision with no
recorded actor stays outside, an actor with no recorded decision
is not invented as a zero, and with no named actor at all the
median is undefined, never 0. Unit counts 7/1/7/12 sort to
1/7/7/12, median 7.
"""

import csv
import io
import unittest
from fractions import Fraction
from typing import cast

from labelward.import_csv import parse_csv
from labelward.pages.all_instruction_attachment_decisions_print import (
    median_all_instruction_attachment_decisions_per_actor,
)
from labelward.store_instructions import InstructionAttachmentDecisionRow4055
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral"]


def entries(
    counts: dict[str | None, int],
) -> list[InstructionAttachmentDecisionRow4055]:
    rows: list[InstructionAttachmentDecisionRow4055] = []
    for actor, count in counts.items():
        for _ in range(count):
            rows.append(
                cast(
                    InstructionAttachmentDecisionRow4055,
                    {
                        "action": "attached",
                        "batch_name": "Batch5293",
                        "detail": "Tone5293",
                        "actor": actor,
                        "created_at": "2027-01-01T00:00:00+00:00",
                    },
                )
            )
    return rows


class AllInstructionAttachmentMedianActor5293Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def batch(self, name: str) -> int:
        result = parse_csv("id,text\nt-1,one\nt-2,two\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        return batch_id

    def test_median_beside_register_and_csv(self) -> None:
        status, sheet = self.day.get("/instruction-attachment-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn(
            "Median instruction-attachment decisions per actor "
            "across batches: undefined",
            sheet,
        )
        status, raw = self.day.get("/instruction-attachment-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows,
            [
                [
                    "batch",
                    "action",
                    "detail",
                    "by",
                    "when",
                    "median_instruction_attachment_decisions_per_batch",
                    "median_all_instruction_attachment_decisions_per_actor",
                ]
            ],
        )

        iset = self.store.create_instruction_set(
            "Tone5293", LABELS, "Label the tone as written.", "Lead5293"
        )
        version_id = iset["versions"][0]["id"]
        alpha = self.batch("Alpha5293")
        beta = self.batch("Beta5293")
        gamma = self.batch("Gamma5293")
        delta_batch = self.batch("DeltaBatch5293")
        self.store.attach_instructions(alpha, version_id, "Lead5293")
        self.store.detach_instructions(alpha, "Lead5293", "wrong5293")
        self.store.attach_instructions(beta, version_id, "Lead5293")
        self.store.attach_instructions(gamma, version_id, "Dana5293")
        self.store.detach_instructions(gamma, "Dana5293", "wrong5293")
        self.store.attach_instructions(delta_batch, version_id, "Mona5293")

        status, sheet = self.day.get("/instruction-attachment-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 6 = Attached 4 + Detached 2", sheet)
        self.assertIn(
            "Median instruction-attachment decisions per actor across batches: 2.00",
            sheet,
        )
        status, raw = self.day.get("/instruction-attachment-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1 + 6)
        self.assertEqual(
            rows[0][-1],
            "median_all_instruction_attachment_decisions_per_actor",
        )
        self.assertTrue(all(row[-1] == "2.00" for row in rows[1:]))

        epsilon = self.batch("Epsilon5293")
        self.store.attach_instructions(epsilon, version_id, "Delta5293")
        self.store.detach_instructions(epsilon, "Delta5293", "wrong5293")
        self.store.attach_instructions(epsilon, version_id, "Delta5293")
        self.store.detach_instructions(epsilon, "Delta5293", "wrong5293")
        status, sheet = self.day.get("/instruction-attachment-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 10 = Attached 6 + Detached 4", sheet)
        self.assertIn(
            "Median instruction-attachment decisions per actor across batches: 2.50",
            sheet,
        )
        status, raw = self.day.get("/instruction-attachment-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1 + 10)
        self.assertTrue(all(row[-1] == "2.50" for row in rows[1:]))

    def test_unit_counts_and_unrecorded_actor(self) -> None:
        self.assertEqual(
            median_all_instruction_attachment_decisions_per_actor(
                entries(
                    {
                        "Alpha5293": 7,
                        "Beta5293": 1,
                        "Gamma5293": 7,
                        "Delta5293": 12,
                        None: 5,
                        "": 3,
                        "   ": 2,
                    }
                )
            ),
            Fraction(7),
        )
        self.assertEqual(
            median_all_instruction_attachment_decisions_per_actor(
                entries({"Alpha5293": 2, "Beta5293": 9, "Gamma5293": 4})
            ),
            Fraction(4),
        )
        self.assertEqual(
            median_all_instruction_attachment_decisions_per_actor(
                entries({"Alpha5293": 3, "Beta5293": 4})
            ),
            Fraction(7, 2),
        )
        self.assertIsNone(
            median_all_instruction_attachment_decisions_per_actor(
                entries({None: 2, "": 1})
            )
        )
        self.assertIsNone(median_all_instruction_attachment_decisions_per_actor([]))


if __name__ == "__main__":
    unittest.main()
