"""Median instruction-attachment decisions per batch beside the register.

Hand-calculated first: Alpha5020 records 3 decisions (attach,
detach, attach), Beta5020 records 1 (attach), Gamma5020 records 2
(attach, detach), and a quiet batch records none and stays
outside. Counts sorted 1/2/3, so the median is 2.00 beside
Decisions 6 on the printable register and every CSV row. Adding
Delta5020 with 4 decisions (attach, detach, attach, detach)
makes counts 1/2/3/4, median (2+3)/2 = 2.50. An empty register
is undefined, never 0, and its CSV is the header only, new
column last. Per actor first: Lead5020, Mona5020, Karim5020,
Dana5020, Sara5020, Omar5020 once each, counts all 1, median
1.00; after Delta5020 Lead5020/Mona5020/Karim5020/Dana5020
twice and Sara5020/Omar5020 once, sorted 1/1/2/2/2/2,
median (2+2)/2 = 2.00.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.import_csv import parse_csv
from labelward.pages.all_instruction_attachment_decisions_print import (
    median_instruction_attachment_decisions_per_batch,
)
from labelward.store import Store
from labelward.store_instructions import InstructionAttachmentDecisionRow4055
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral"]


def make_batch(store: Store, name: str) -> int:
    result = parse_csv("id,text\nt-1,one\nt-2,two\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    assert batch_id is not None
    return int(batch_id)


class InstructionAttachmentMedianDecisions5020Test(unittest.TestCase):
    def test_median_unit_counts(self) -> None:
        def entries(
            counts: dict[str, int],
        ) -> list[InstructionAttachmentDecisionRow4055]:
            return [
                {
                    "batch_name": name,
                    "action": "attached",
                    "detail": "",
                    "actor": "",
                    "created_at": "",
                }
                for name, count in counts.items()
                for _ in range(count)
            ]

        self.assertEqual(
            median_instruction_attachment_decisions_per_batch(
                entries({"Alpha5020": 3, "Beta5020": 1, "Gamma5020": 2})
            ),
            Fraction(2),
        )
        self.assertEqual(
            median_instruction_attachment_decisions_per_batch(
                entries({"Alpha5020": 1, "Beta5020": 4})
            ),
            Fraction(5, 2),
        )
        self.assertIsNone(median_instruction_attachment_decisions_per_batch([]))

    def test_median_beside_register_counts_print_and_csv(self) -> None:
        day = HttpDay()
        try:
            store = day.store
            status, sheet = day.get("/instruction-attachment-decisions/print")
            self.assertEqual(status, 200)
            self.assertIn(
                "Median instruction-attachment decisions per batch: undefined",
                sheet,
            )
            status, raw = day.get("/instruction-attachment-decisions.csv")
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

            iset = store.create_instruction_set(
                "Tone5020", LABELS, "Label the tone as written.", "Lead5020"
            )
            version_id = iset["versions"][0]["id"]
            alpha = make_batch(store, "Alpha5020")
            beta = make_batch(store, "Beta5020")
            gamma = make_batch(store, "Gamma5020")
            make_batch(store, "Quiet5020")
            store.attach_instructions(alpha, version_id, "Lead5020")
            store.detach_instructions(alpha, "Mona5020", "wrong")
            store.attach_instructions(alpha, version_id, "Karim5020")
            store.attach_instructions(beta, version_id, "Dana5020")
            store.attach_instructions(gamma, version_id, "Sara5020")
            store.detach_instructions(gamma, "Omar5020", "wrong")

            status, sheet = day.get("/instruction-attachment-decisions/print")
            self.assertEqual(status, 200)
            self.assertIn("Decisions 6 = Attached 4 + Detached 2", sheet)
            self.assertIn(
                "Median instruction-attachment decisions per batch: 2.00",
                sheet,
            )
            self.assertIn(
                "Median instruction-attachment decisions per actor "
                "across batches: 1.00",
                sheet,
            )
            status, raw = day.get("/instruction-attachment-decisions.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(len(rows), 1 + 6)
            self.assertEqual([r[5] for r in rows[1:]], ["2.00"] * 6)
            self.assertEqual([r[6] for r in rows[1:]], ["1.00"] * 6)

            delta = make_batch(store, "Delta5020")
            store.attach_instructions(delta, version_id, "Lead5020")
            store.detach_instructions(delta, "Mona5020", "wrong")
            store.attach_instructions(delta, version_id, "Karim5020")
            store.detach_instructions(delta, "Dana5020", "wrong")

            status, sheet = day.get("/instruction-attachment-decisions/print")
            self.assertEqual(status, 200)
            self.assertIn("Decisions 10 = Attached 6 + Detached 4", sheet)
            self.assertIn(
                "Median instruction-attachment decisions per batch: 2.50",
                sheet,
            )
            self.assertIn(
                "Median instruction-attachment decisions per actor "
                "across batches: 2.00",
                sheet,
            )
            status, raw = day.get("/instruction-attachment-decisions.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(len(rows), 1 + 10)
            self.assertEqual([r[5] for r in rows[1:]], ["2.50"] * 10)
            self.assertEqual([r[6] for r in rows[1:]], ["2.00"] * 10)
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
