"""Printable label balance sheet (sheet 3517).

Hand-calculated first: 10 finals, +cat 6, <dog> 3, bird 1, so
shares 60/30/10%. Leader targets +cat=50, <dog>=25, bird=15,
fish=10 (sum 100) give expected 5.0/2.5/1.5/1.0, count deltas
+1/+0.5/-0.5/-1 and percentage-point deltas +10/+5/-5/-10. Fish
has a target and no finals and stays visible. No targets, no
print: there is no default target to invent.
"""

import csv
import io
import json
import unittest
import urllib.parse

from labelward.importers import parse_csv, parse_label_studio
from tests.http_helper import HttpDay

LABELS = ["+cat", "<dog>", "bird"]
FINALS = ["+cat"] * 6 + ["<dog>"] * 3 + ["bird"]
TARGETS = "+cat=50\n<dog>=25\nbird=15\nfish=10"


class BalancePrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        tasks = [
            {
                "id": number,
                "data": {"text": f"message {number}"},
                "annotations": [
                    {
                        "completed_by_name": name,
                        "result": [{"type": "choices", "value": {"choices": [label]}}],
                    }
                    for name in ("Lina", "Yara")
                ],
            }
            for number, label in enumerate(FINALS, start=1)
        ]
        result = parse_label_studio(json.dumps(tasks), LABELS)
        self.assertFalse(result["errors"], result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "balance-print-batch",
            "classification",
            LABELS,
            "label_studio",
            result,
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        self.query = urllib.parse.urlencode({"targets": TARGETS})

    def tearDown(self) -> None:
        self.day.close()

    def test_print_sheet_same_numbers_no_form(self) -> None:
        day, batch_id, query = self.day, self.batch_id, self.query
        status, page = day.get(f"/batch/{batch_id}/balance?{query}")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{batch_id}/balance/print?targets=", page)

        status, sheet = day.get(f"/batch/{batch_id}/balance/print?{query}")
        self.assertEqual(status, 200)
        for text in (
            "Printable label balance",
            "balance-print-batch",
            "final labels",
            "total 10",
            "+cat",
            "60.0000%",
            "50%",
            "expected 5.0000",
            "+1.0000",
            "+10.0000",
            "&lt;dog&gt;",
            "30.0000%",
            "expected 2.5000",
            "+0.5000",
            "bird",
            "10.0000%",
            "expected 1.5000",
            "-0.5000",
            "-5.0000",
            "fish",
            "expected 1.0000",
            "-1.0000",
            "-10.0000",
            "Prepared by / date",
            "Reviewed by / date",
            "@media print",
        ):
            self.assertIn(text, sheet)
        self.assertNotIn("<dog>", sheet)
        for absent in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(absent, sheet)

        # Same numbers as the CSV of the same report.
        status, raw, _ = day.request("GET", f"/batch/{batch_id}/balance.csv?{query}")
        self.assertEqual(status, 200)
        rows = {r["label"]: r for r in csv.DictReader(io.StringIO(raw.decode()))}
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows["'+cat"]["final_count"], "6")
        self.assertEqual(rows["'+cat"]["expected_count"], "5.0000")
        self.assertEqual(rows["'+cat"]["delta_count"], "1.0000")
        self.assertEqual(rows["<dog>"]["delta_percent_points"], "5.0000")
        self.assertEqual(rows["bird"]["delta_count"], "-0.5000")
        self.assertEqual(rows["fish"]["final_count"], "0")
        self.assertEqual(rows["fish"]["delta_count"], "-1.0000")

    def test_no_targets_and_bad_targets_refused_by_name(self) -> None:
        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_id}/balance/print"
        )
        self.assertEqual(status, 400)
        self.assertIn("no target", raw.decode())

        bad = urllib.parse.urlencode({"targets": "+cat=50\nbird=40"})
        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_id}/balance/print?{bad}"
        )
        self.assertEqual(status, 400)
        self.assertIn("sum to 90", raw.decode())

    def test_empty_archived_and_unknown(self) -> None:
        result = parse_csv("id,text\nE1,one\n", LABELS)
        batch_id, _ = self.store.create_batch_from_import(
            "empty-balance", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        query = urllib.parse.urlencode({"targets": "fish=100"})
        status, sheet = self.day.get(f"/batch/{batch_id}/balance/print?{query}")
        self.assertEqual(status, 200)
        self.assertIn("No finals yet", sheet)
        self.assertIn("fish", sheet)
        self.assertNotIn("<form", sheet)

        for item in self.store.list_items(batch_id):
            self.store.exclude_item(item["id"], "client withdrew", "QA lead")
        self.store.archive_batch(batch_id, "QA lead", "finished and filed")
        status, sheet = self.day.get(f"/batch/{batch_id}/balance/print?{query}")
        self.assertEqual(status, 200)
        self.assertIn("archived", sheet)

        status, _ = self.day.get(f"/batch/999999/balance/print?{query}")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
