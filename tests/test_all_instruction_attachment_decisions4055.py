"""Printable instruction-attachment decisions across batches.

Hand-calculated first: instruction set "=Tone <4055>" version 1.
Alpha4055 attach by "=Lead <4055>", detach by Mona4055 why
"=wrong <4055>", attach again by Karim4055; Beta4055 attach by
Dana4055. Register: Decisions 4 = Attached 3 + Detached 1, newest
first Dana/Karim/Mona/Lead, batches Beta/Alpha/Alpha/Alpha, CSV
header + 4 with formula cells escaped. Empty: Decisions 0 named,
CSV header only. Both read the same instructions-attached /
instructions-detached events the per-batch history register reads.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral"]


class AllInstructionAttachmentDecisions4055Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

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

    def test_register_newest_first_and_empty(self) -> None:
        day = self.day
        status, sheet = day.get("/instruction-attachment-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable instruction-attachment decisions", sheet)
        self.assertIn("Decisions 0 = Attached 0 + Detached 0", sheet)
        self.assertIn("No instruction-attachment decision", sheet)
        status, raw = day.get("/instruction-attachment-decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)

        iset = self.store.create_instruction_set(
            "=Tone <4055>", LABELS, "Label the tone as written.", "=Lead <4055>"
        )
        version_id = iset["versions"][0]["id"]
        alpha = self._batch("Alpha4055")
        beta = self._batch("Beta4055")
        self.store.attach_instructions(alpha, version_id, "=Lead <4055>")
        self.store.detach_instructions(alpha, "Mona4055", "=wrong <4055>")
        self.store.attach_instructions(alpha, version_id, "Karim4055")
        self.store.attach_instructions(beta, version_id, "Dana4055")

        status, page = day.get(f"/batch/{alpha}")
        self.assertEqual(status, 200)
        self.assertIn("/instruction-attachment-decisions/print", page)
        self.assertIn("/instruction-attachment-decisions.csv", page)

        status, sheet = day.get("/instruction-attachment-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 4 = Attached 3 + Detached 1", sheet)
        self.assertIn("Beta4055", sheet)
        self.assertIn("Alpha4055", sheet)
        self.assertIn("=wrong &lt;4055&gt;", sheet)
        self.assertIn("=Lead &lt;4055&gt;", sheet)
        order = ["Dana4055", "Karim4055", "Mona4055", "=Lead &lt;4055&gt;"]
        positions = [sheet.index(name) for name in order]
        self.assertEqual(positions, sorted(positions))
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)

        status, raw = day.get("/instruction-attachment-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            [
                "batch",
                "action",
                "detail",
                "by",
                "when",
                "median_instruction_attachment_decisions_per_batch",
                "median_all_instruction_attachment_decisions_per_actor",
            ],
        )
        # Alpha4055 3 decisions, Beta4055 1: median (1+3)/2 = 2.00.
        self.assertEqual([r[5] for r in rows[1:]], ["2.00"] * 4)
        # Four named actors, one decision each: median 1.00.
        self.assertEqual([r[6] for r in rows[1:]], ["1.00"] * 4)
        self.assertEqual(len(rows), 1 + 4)
        self.assertEqual(
            [r[0] for r in rows[1:]],
            ["Beta4055", "Alpha4055", "Alpha4055", "Alpha4055"],
        )
        self.assertEqual(
            [r[1] for r in rows[1:]],
            ["attached", "attached", "detached", "attached"],
        )
        self.assertEqual(rows[3][2], "'=wrong <4055>")
        self.assertEqual(rows[4][3], "'=Lead <4055>")


if __name__ == "__main__":
    unittest.main()
