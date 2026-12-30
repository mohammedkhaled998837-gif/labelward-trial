"""Printable labeler throughput sheet (sheet 3506).

Hand-calculated first: Aya 100/200/300 s -> answered 3, timed 3,
untimed 0, total 600, mean/median 200, 18 tasks/hour.
=Bilal 45/135 -> total 180, mean/median 90, 40/hour.
<Carmen> 2 answers with no lead_time -> timed 0, rate undefined.
Dalia 0/0 -> timed 2, total 0, mean/median 0, rate undefined,
never infinite. Totals: answered 9, timed 7, untimed 2, 780 s.
Undefined is never shown as 0.
"""

import csv
import io
import json
import unittest

from labelward.importers import parse_csv, parse_label_studio
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]
TIMES: dict[str, list[float | None]] = {
    "Aya": [100, 200, 300],
    "=Bilal": [45, 135],
    "<Carmen>": [None, None],
    "Dalia": [0, 0],
}


def annotation(name: str, lead_time: float | None) -> dict[str, object]:
    ann: dict[str, object] = {
        "completed_by_name": name,
        "result": [{"type": "choices", "value": {"choices": ["positive"]}}],
    }
    if lead_time is not None:
        ann["lead_time"] = lead_time
    return ann


class ThroughputPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        tasks: list[dict[str, object]] = []
        number = 0
        for name, times in TIMES.items():
            for lead_time in times:
                number += 1
                tasks.append(
                    {
                        "id": number,
                        "data": {"text": f"message {number}"},
                        "annotations": [annotation(name, lead_time)],
                    }
                )
        result = parse_label_studio(json.dumps(tasks), LABELS)
        self.assertFalse(result["errors"], result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "throughput-print-batch",
            "classification",
            LABELS,
            "label_studio",
            result,
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id

    def tearDown(self) -> None:
        self.day.close()

    def test_print_sheet_same_numbers_no_form(self) -> None:
        day, batch_id = self.day, self.batch_id
        status, page = day.get(f"/batch/{batch_id}/throughput")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{batch_id}/throughput/print", page)

        status, sheet = day.get(f"/batch/{batch_id}/throughput/print")
        self.assertEqual(status, 200)
        for text in (
            "Printable labeler throughput",
            "throughput-print-batch",
            "Aya",
            "600.0000",
            "200.0000",
            "18.0000",
            "=Bilal",
            "180.0000",
            "90.0000",
            "40.0000",
            "&lt;Carmen&gt;",
            "Dalia",
            "undefined",
            "answered 9",
            "timed 7",
            "no recorded time 2",
            "780.0000",
            "Prepared by / date",
            "Reviewed by / date",
            "@media print",
        ):
            self.assertIn(text, sheet)
        self.assertNotIn("<Carmen>", sheet)
        for absent in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(absent, sheet)

        # Same numbers as the CSV of the same report.
        status, raw, _ = day.request("GET", f"/batch/{batch_id}/throughput.csv")
        self.assertEqual(status, 200)
        rows = {r["labeler"]: r for r in csv.DictReader(io.StringIO(raw.decode()))}
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows["Aya"]["tasks_per_hour"], "18.0000")
        self.assertEqual(rows["Aya"]["median_seconds"], "200.0000")
        self.assertEqual(rows["'=Bilal"]["tasks_per_hour"], "40.0000")
        self.assertEqual(rows["<Carmen>"]["tasks_per_hour"], "undefined")
        self.assertEqual(rows["Dalia"]["tasks_per_hour"], "undefined")
        self.assertEqual(rows["<Carmen>"]["untimed"], "2")

    def test_empty_archived_and_unknown(self) -> None:
        result = parse_csv("id,text\nE1,one\n", LABELS)
        batch_id, _ = self.store.create_batch_from_import(
            "empty-throughput", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        status, sheet = self.day.get(f"/batch/{batch_id}/throughput/print")
        self.assertEqual(status, 200)
        self.assertIn("No labeler is assigned yet.", sheet)
        self.assertNotIn("<form", sheet)

        for item in self.store.list_items(batch_id):
            self.store.exclude_item(item["id"], "client withdrew", "QA lead")
        self.store.archive_batch(batch_id, "QA lead", "finished and filed")
        status, sheet = self.day.get(f"/batch/{batch_id}/throughput/print")
        self.assertEqual(status, 200)
        self.assertIn("archived", sheet)

        status, _ = self.day.get("/batch/999999/throughput/print")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
