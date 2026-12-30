"""Fastest/slowest/range beside throughput median (sheet 4685).

Hand-calculated first: 60/120/180/240 s has fastest 60, slowest 240,
and range 240 - 60 = 180 s. The screen example 100/200/300 s has
fastest 100, slowest 300, range 200 s. No recorded time is undefined,
never 0; one recorded time gives fastest = slowest and a real
range of 0.
"""

import csv
import io
import json
import unittest
from typing import cast

from labelward.importers import parse_label_studio
from labelward.throughput import throughput_csv, throughput_report
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def annotation(name: str, lead_time: float | None) -> dict[str, object]:
    ann: dict[str, object] = {
        "completed_by_name": name,
        "result": [{"type": "choices", "value": {"choices": ["positive"]}}],
    }
    if lead_time is not None:
        ann["lead_time"] = lead_time
    return ann


class ThroughputRangeUnitTest(unittest.TestCase):
    def test_range_and_undefined(self) -> None:
        report = throughput_report(
            [(1, "Sara"), (2, "Mona"), (3, "Omar")],
            [
                (1, "Sara", 60.0),
                (1, "Sara", 120.0),
                (1, "Sara", 180.0),
                (1, "Sara", 240.0),
                (1, "Sara", None),
                (2, "Mona", None),
                (3, "Omar", 45.0),
            ],
        )
        rows = {row["labeler_name"]: row for row in report["labelers"]}
        self.assertEqual(rows["Sara"]["fastest_seconds"], 60.0)
        self.assertEqual(rows["Sara"]["slowest_seconds"], 240.0)
        self.assertEqual(rows["Sara"]["range_seconds"], 180.0)
        self.assertIsNone(rows["Mona"]["fastest_seconds"])
        self.assertIsNone(rows["Mona"]["slowest_seconds"])
        self.assertIsNone(rows["Mona"]["range_seconds"])
        self.assertEqual(rows["Omar"]["fastest_seconds"], 45.0)
        self.assertEqual(rows["Omar"]["slowest_seconds"], 45.0)
        self.assertEqual(rows["Omar"]["range_seconds"], 0.0)

        csv_rows = {
            row["labeler"]: row
            for row in csv.DictReader(io.StringIO(throughput_csv(report)))
        }
        self.assertEqual(csv_rows["Sara"]["fastest_seconds"], "60.0000")
        self.assertEqual(csv_rows["Sara"]["slowest_seconds"], "240.0000")
        self.assertEqual(csv_rows["Sara"]["range_seconds"], "180.0000")
        self.assertEqual(csv_rows["Mona"]["range_seconds"], "undefined")
        self.assertEqual(csv_rows["Omar"]["range_seconds"], "0.0000")


class ThroughputRangeScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        tasks: list[dict[str, object]] = []
        for number, lead_time in enumerate((100, 200, 300), start=1):
            tasks.append(
                {
                    "id": number,
                    "data": {"text": f"message {number}"},
                    "annotations": [annotation("Aya", lead_time)],
                }
            )
        result = parse_label_studio(json.dumps(tasks), LABELS)
        self.assertFalse(result["errors"], result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "throughput-range-batch", "classification", LABELS, "label_studio", result
        )
        self.batch_id = cast(int, batch_id)

    def tearDown(self) -> None:
        self.day.close()

    def test_screen_print_and_csv_same_range(self) -> None:
        status, page = self.day.get(f"/batch/{self.batch_id}/throughput")
        self.assertEqual(status, 200)
        for text in (
            "Fastest seconds",
            "Slowest seconds",
            "Range seconds",
            "100.0000",
            "300.0000",
            "200.0000",
            "NIST",
        ):
            self.assertIn(text, page)

        status, sheet = self.day.get(f"/batch/{self.batch_id}/throughput/print")
        self.assertEqual(status, 200)
        for text in ("Fastest seconds", "Range seconds", "200.0000", "NIST"):
            self.assertIn(text, sheet)

        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_id}/throughput.csv"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual(rows[0]["fastest_seconds"], "100.0000")
        self.assertEqual(rows[0]["slowest_seconds"], "300.0000")
        self.assertEqual(rows[0]["range_seconds"], "200.0000")


if __name__ == "__main__":
    unittest.main()
