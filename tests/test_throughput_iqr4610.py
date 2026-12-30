"""Lead-time quartiles and IQR beside throughput centre (sheet 4610).

Hand-calculated first: 60/120/180/240 s with inclusive linear
interpolation (position 1 + (n - 1) * p) gives Q1 at 1.75 = 105,
Q3 at 3.25 = 195, and IQR 90. The screen example 100/200/300
gives Q1 150, Q3 250, IQR 100. No recorded time is undefined,
never 0; one recorded time has Q1 = Q3 = that time and IQR 0.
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


class ThroughputIqrUnitTest(unittest.TestCase):
    def test_quartiles_iqr_and_undefined(self) -> None:
        report = throughput_report(
            [(1, "Sara"), (2, "Mona"), (3, "Omar")],
            [
                (1, "Sara", 60.0),
                (1, "Sara", 120.0),
                (1, "Sara", 180.0),
                (1, "Sara", 240.0),
                (2, "Mona", None),
                (3, "Omar", 45.0),
            ],
        )
        rows = {row["labeler_name"]: row for row in report["labelers"]}
        self.assertEqual(rows["Sara"]["first_quartile_seconds"], 105.0)
        self.assertEqual(rows["Sara"]["third_quartile_seconds"], 195.0)
        self.assertEqual(rows["Sara"]["interquartile_range_seconds"], 90.0)
        self.assertIsNone(rows["Mona"]["first_quartile_seconds"])
        self.assertIsNone(rows["Mona"]["third_quartile_seconds"])
        self.assertIsNone(rows["Mona"]["interquartile_range_seconds"])
        self.assertEqual(rows["Omar"]["first_quartile_seconds"], 45.0)
        self.assertEqual(rows["Omar"]["third_quartile_seconds"], 45.0)
        self.assertEqual(rows["Omar"]["interquartile_range_seconds"], 0.0)

        csv_rows = {
            row["labeler"]: row
            for row in csv.DictReader(io.StringIO(throughput_csv(report)))
        }
        self.assertEqual(csv_rows["Sara"]["first_quartile_seconds"], "105.0000")
        self.assertEqual(csv_rows["Sara"]["third_quartile_seconds"], "195.0000")
        self.assertEqual(csv_rows["Sara"]["interquartile_range_seconds"], "90.0000")
        self.assertEqual(csv_rows["Mona"]["interquartile_range_seconds"], "undefined")


class ThroughputIqrScreenTest(unittest.TestCase):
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
            "throughput-iqr-batch", "classification", LABELS, "label_studio", result
        )
        self.batch_id = cast(int, batch_id)

    def tearDown(self) -> None:
        self.day.close()

    def test_screen_print_and_csv_same_iqr(self) -> None:
        status, page = self.day.get(f"/batch/{self.batch_id}/throughput")
        self.assertEqual(status, 200)
        for text in ("First quartile seconds", "150.0000", "250.0000", "100.0000"):
            self.assertIn(text, page)

        status, sheet = self.day.get(f"/batch/{self.batch_id}/throughput/print")
        self.assertEqual(status, 200)
        for text in ("Interquartile range seconds", "150.0000", "250.0000"):
            self.assertIn(text, sheet)

        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_id}/throughput.csv"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual(rows[0]["first_quartile_seconds"], "150.0000")
        self.assertEqual(rows[0]["third_quartile_seconds"], "250.0000")
        self.assertEqual(rows[0]["interquartile_range_seconds"], "100.0000")


if __name__ == "__main__":
    unittest.main()
