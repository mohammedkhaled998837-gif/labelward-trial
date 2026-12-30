"""Printable instructions history register sheet and CSV per batch.

Hand-calculated first: batch (2 tasks) and instruction set
"=Tone <3829>" version 1. Attach by "=Lead <3829>", detach before
assignment by Mona3829 why "=wrong <3829>", then attach again by
Omar3829. Register: Instruction events 3 = attached 2 + detached 1,
newest first (attached by Omar3829, detached by Mona3829 with
"=wrong <3829>", attached by "=Lead <3829>"), CSV header + 3 rows
with formula cells escaped. The companion batch never attached
anything: 0 named empty, CSV header only. Both read the same
list_events rows as the batch screen's event log, filtered to
instructions-attached / instructions-detached.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral"]


class InstructionsHistoryPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        iset = self.store.create_instruction_set(
            "=Tone <3829>",
            LABELS,
            "Label the tone as written.",
            "=Lead <3829>",
        )
        self.version_id = iset["versions"][0]["id"]
        self.main = self._batch("History main")
        self.companion = self._batch("History companion")
        self.store.attach_instructions(self.main, self.version_id, "=Lead <3829>")
        self.store.detach_instructions(self.main, "Mona3829", "=wrong <3829>")
        self.store.attach_instructions(self.main, self.version_id, "Omar3829")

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

    def test_printable_register_newest_first(self) -> None:
        day = self.day
        events = [
            e
            for e in self.store.list_events(
                self.main, self.store.count_events(self.main)
            )
            if e["kind"] in ("instructions-attached", "instructions-detached")
        ]
        self.assertEqual(len(events), 3)
        self.assertEqual(
            [e["kind"] for e in events],
            [
                "instructions-attached",
                "instructions-detached",
                "instructions-attached",
            ],
        )

        status, page = day.get(f"/batch/{self.main}")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{self.main}/instructions-history/print", page)
        self.assertIn(f"/batch/{self.main}/instructions-history.csv", page)

        status, sheet = day.get(f"/batch/{self.main}/instructions-history/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable instructions history", sheet)
        self.assertIn("Instruction events 3", sheet)
        self.assertIn("attached 2", sheet)
        self.assertIn("detached 1", sheet)
        self.assertIn("Omar3829", sheet)
        self.assertIn("Mona3829", sheet)
        self.assertIn("=wrong &lt;3829&gt;", sheet)
        self.assertIn("=Lead &lt;3829&gt;", sheet)
        self.assertLess(sheet.index("Omar3829"), sheet.index("Mona3829"))
        self.assertLess(sheet.index("Mona3829"), sheet.index("=Lead &lt;3829&gt;"))
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)

        status, raw = day.get(f"/batch/{self.main}/instructions-history.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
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
        self.assertEqual([r[-1] for r in rows[1:]], ["1.00"] * 3)
        self.assertEqual(len(rows), 1 + 3)
        self.assertEqual(
            [r[0] for r in rows[1:]],
            [
                "instructions-attached",
                "instructions-detached",
                "instructions-attached",
            ],
        )
        self.assertEqual(rows[1][2], "Omar3829")
        self.assertEqual(rows[2][1], "'=wrong <3829>")
        self.assertEqual(rows[2][2], "Mona3829")
        self.assertEqual(rows[3][2], "'=Lead <3829>")

    def test_empty_and_unknown(self) -> None:
        day = self.day
        status, sheet = day.get(f"/batch/{self.companion}/instructions-history/print")
        self.assertEqual(status, 200)
        self.assertIn("Instruction events 0", sheet)
        self.assertIn("No instruction version has been attached", sheet)
        status, raw = day.get(f"/batch/{self.companion}/instructions-history.csv")
        self.assertEqual(status, 200)
        self.assertEqual(
            list(csv.reader(io.StringIO(raw))),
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
        for path in (
            "/batch/999999/instructions-history/print",
            "/batch/999999/instructions-history.csv",
        ):
            status, _ = day.get(path)
            self.assertEqual(status, 404, path)


if __name__ == "__main__":
    unittest.main()
