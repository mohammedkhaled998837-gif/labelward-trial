"""Printable label drift sheet (sheet 3519).

Hand-calculated first: A finals 10 = positive 5, negative 3,
neutral 2 (50/30/20%); B finals 10 = positive 2, negative 5,
neutral 2, =spam 1 (20/50/20/10%). Delta percentage points
(B - A): positive -30, negative +20, neutral 0, =spam +10
(absent from A, zero count, stays visible). Total variation
distance = half of 30+20+0+10 = 30.0000 points. No other batch
chosen: print refuses by name like the CSV (no default pairing).
"""

import csv
import io
import json
import unittest

from labelward.importers import parse_csv, parse_label_studio
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral", "=spam"]
LABELS_A = ["positive"] * 5 + ["negative"] * 3 + ["neutral"] * 2
LABELS_B = ["positive"] * 2 + ["negative"] * 5 + ["neutral"] * 2 + ["=spam"]


def batch_tasks(labels: list[str], prefix: str) -> str:
    tasks = []
    for no, label in enumerate(labels, start=1):
        tasks.append(
            {
                "id": f"{prefix}{no}",
                "data": {"text": f"message {prefix}{no}"},
                "annotations": [
                    {
                        "completed_by_name": name,
                        "result": [{"type": "choices", "value": {"choices": [label]}}],
                    }
                    for name in ("Lina", "Yara")
                ],
            }
        )
    return json.dumps(tasks)


class DriftPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.batch_a = self._import("=drift-a", LABELS_A, "A")
        self.batch_b = self._import("<drift-b>", LABELS_B, "B")

    def tearDown(self) -> None:
        self.day.close()

    def _import(self, name: str, labels: list[str], prefix: str) -> int:
        result = parse_label_studio(batch_tasks(labels, prefix), LABELS)
        self.assertFalse(result["errors"], result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "label_studio", result
        )
        assert isinstance(batch_id, int)
        return batch_id

    def test_print_sheet_same_numbers_no_form(self) -> None:
        day, a, b = self.day, self.batch_a, self.batch_b
        status, page = day.get(f"/batch/{a}/drift?other={b}")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{a}/drift/print?other={b}", page)

        status, sheet = day.get(f"/batch/{a}/drift/print?other={b}")
        self.assertEqual(status, 200)
        for text in (
            "Printable label drift",
            "=drift-a",
            "&lt;drift-b&gt;",
            "total 10",
            "50.0000%",
            "30.0000%",
            "20.0000%",
            "10.0000%",
            "-30.0000",
            "+20.0000",
            "+10.0000",
            "=spam",
            "30.0000 percentage points",
            "Prepared by / date",
            "Reviewed by / date",
            "@media print",
        ):
            self.assertIn(text, sheet)
        self.assertNotIn("<drift-b>", sheet)
        for absent in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(absent, sheet)

        # Same numbers as the CSV of the same report.
        status, raw, _ = day.request("GET", f"/batch/{a}/drift.csv?other={b}")
        self.assertEqual(status, 200)
        rows = {r["label"]: r for r in csv.DictReader(io.StringIO(raw.decode()))}
        self.assertEqual(rows["positive"]["count_a"], "5")
        self.assertEqual(rows["positive"]["share_a_percent"], "50.0000")
        self.assertEqual(rows["positive"]["delta_percent_points"], "-30.0000")
        self.assertEqual(rows["'=spam"]["count_a"], "0")
        self.assertEqual(rows["'=spam"]["delta_percent_points"], "10.0000")
        self.assertEqual(rows["positive"]["batch_a"], "'=drift-a")
        self.assertEqual(
            rows["positive"]["total_variation_distance_percent_points"], "30.0000"
        )

    def test_refusals_empty_archived_and_unknown(self) -> None:
        day, a, b = self.day, self.batch_a, self.batch_b
        # No pairing chosen, itself, unknown, non-number: refused
        # by name, nothing printed as a comparison.
        for suffix, named in (
            ("", "no default"),
            (f"?other={a}", "itself"),
            ("?other=999999", "999999"),
            ("?other=next-week", "next-week"),
        ):
            status, raw, _ = day.request("GET", f"/batch/{a}/drift/print{suffix}")
            self.assertEqual(status, 400, suffix)
            self.assertIn(named, raw.decode())

        # Empty side: shares and distance undefined, never zero.
        result = parse_csv("id,text\nE1,one\n", LABELS)
        empty_id, _ = self.store.create_batch_from_import(
            "empty-drift", "classification", LABELS, "csv", result
        )
        assert isinstance(empty_id, int)
        status, sheet = day.get(f"/batch/{empty_id}/drift/print?other={b}")
        self.assertEqual(status, 200)
        self.assertIn("undefined", sheet)
        self.assertIn("total 0", sheet)
        self.assertNotIn("<form", sheet)

        for item in self.store.list_items(a):
            self.store.exclude_item(item["id"], "client withdrew", "QA lead")
        self.store.archive_batch(a, "QA lead", "finished and filed")
        status, sheet = day.get(f"/batch/{a}/drift/print?other={b}")
        self.assertEqual(status, 200)
        self.assertIn("archived", sheet)

        status, _ = day.get(f"/batch/999999/drift/print?other={b}")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
