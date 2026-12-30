"""Median assignments per cited instruction version (batch sheet).

Hand-calculated first: batch of 3 tasks. Version 1 attached,
assign Sara5378/Omar5378 overlap 0 -> 3 assignments cite
version 1; submit all 3. Version 2 written, in force, attached
with a reason; assign overlap 2 -> 2 assignments cite version 2;
submit both. Version 3 likewise; assign overlap 3 -> 1 assignment
cites version 3. Cited counts 3/2/1 sorted 1/2/3, median 2.00
beside Attached 1, Cited versions 3, on the sheet and every CSV
row (7 columns, median last). Version 4 attached with no citing
assignment stays outside, not a zero: median stays 2.00. Nothing
attached: undefined, never 0. Unit: counts 7/1/7/12 sorted
1/7/7/12 median 7; even 3/4 median 7/2; empty None.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.import_csv import parse_csv
from labelward.pages.batch_instructions_print import (
    median_assignments_per_cited_version,
)
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral"]


def cited(count: int) -> dict[str, object]:
    return {
        "version_id": count,
        "version_no": count,
        "set_name": "Tone5378",
        "label": f"Tone5378 version {count}",
        "assignments": count,
    }


class CitedVersionMedianTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def test_unit_counts(self) -> None:
        rows = [cited(n) for n in (7, 1, 7, 12)]
        self.assertEqual(median_assignments_per_cited_version(rows), Fraction(7))
        self.assertEqual(
            median_assignments_per_cited_version([cited(3), cited(4)]),
            Fraction(7, 2),
        )
        self.assertIsNone(median_assignments_per_cited_version([]))

    def _submit_pending(self, batch_id: int) -> None:
        for row in self.store.assignments_for_batch(batch_id):
            if row["status"] == "pending":
                self.store.submit(row["id"], [{"label": "positive"}])

    def test_sheet_and_csv_median(self) -> None:
        store = self.store
        sara, _ = store.add_labeler("Sara5378")
        omar, _ = store.add_labeler("Omar5378")
        mona, _ = store.add_labeler("Mona5378")
        result = parse_csv("id,text\nt-0,first\nt-1,second\nt-2,third\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = store.create_batch_from_import(
            "Tone batch5378", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)

        # Nothing attached: undefined, never 0.
        status, sheet = self.day.get(f"/batch/{batch_id}/instructions/print")
        self.assertEqual(status, 200)
        self.assertIn("Median assignments per cited version: undefined", sheet)
        status, raw = self.day.get(f"/batch/{batch_id}/instructions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(rows[0][-1], "median_assignments_per_cited_version")
        self.assertEqual(len(rows[0]), 7)
        self.assertEqual(rows[1][-1], "undefined")

        iset = store.create_instruction_set(
            "Tone5378", LABELS, "Label the tone as written.", "Lead5378"
        )
        store.attach_instructions(batch_id, iset["versions"][0]["id"], "Lead5378")
        store.assign_batch(batch_id, [sara["id"], omar["id"]], 0)
        self._submit_pending(batch_id)

        for version_no, overlap in ((2, 2), (3, 3)):
            version = store.add_instruction_version(
                iset["id"],
                f"Label the tone as written, wording {version_no}.",
                f"wording {version_no} clearer",
                "Lead5378",
            )
            store.activate_instruction_version(version["id"], "Lead5378")
            store.attach_instructions(
                batch_id,
                version["id"],
                "Lead5378",
                f"cite wording {version_no} from now",
            )
            store.assign_batch(batch_id, [sara["id"], omar["id"], mona["id"]], overlap)
            self._submit_pending(batch_id)

        status, sheet = self.day.get(f"/batch/{batch_id}/instructions/print")
        self.assertEqual(status, 200)
        self.assertIn("Attached 1", sheet)
        self.assertIn("Cited versions 3", sheet)
        self.assertIn("Median assignments per cited version: 2.00", sheet)
        status, raw = self.day.get(f"/batch/{batch_id}/instructions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1 + 4)
        self.assertTrue(all(len(row) == 7 for row in rows))
        self.assertEqual([row[-1] for row in rows[1:]], ["2.00"] * 4)

        # Version 4 attached, no assignment cites it: outside, no zero.
        version = store.add_instruction_version(
            iset["id"],
            "Label the tone as written, wording 4.",
            "wording 4 clearer",
            "Lead5378",
        )
        store.activate_instruction_version(version["id"], "Lead5378")
        store.attach_instructions(
            batch_id, version["id"], "Lead5378", "cite wording 4 from now"
        )
        status, sheet = self.day.get(f"/batch/{batch_id}/instructions/print")
        self.assertEqual(status, 200)
        self.assertIn("Cited versions 3", sheet)
        self.assertIn("Median assignments per cited version: 2.00", sheet)


if __name__ == "__main__":
    unittest.main()
