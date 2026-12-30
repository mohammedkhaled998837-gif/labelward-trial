"""Tukey trimean beside throughput median (sheet 4680).

Hand-calculated first: 60/120/180/600 s has median 150, type-7
Q1 105 and Q3 285, so the trimean (Q1 + 2*median + Q3) / 4 is
(105 + 300 + 285) / 4 = 172.5 s. The screen example 100/200/900 s
has median 200, Q1 150 and Q3 550, so its trimean is
(150 + 400 + 550) / 4 = 275 s. No recorded time is undefined,
never 0; one recorded time is its own trimean.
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


class ThroughputTrimeanUnitTest(unittest.TestCase):
    def test_trimean_and_undefined(self) -> None:
        report = throughput_report(
            [(1, "Sara"), (2, "Mona"), (3, "Omar")],
            [
                (1, "Sara", 60.0),
                (1, "Sara", 120.0),
                (1, "Sara", 180.0),
                (1, "Sara", 600.0),
                (2, "Mona", None),
                (3, "Omar", 45.0),
            ],
        )
        rows = {row["labeler_name"]: row for row in report["labelers"]}
        self.assertEqual(rows["Sara"]["trimean_seconds"], 172.5)
        self.assertIsNone(rows["Mona"]["trimean_seconds"])
        self.assertEqual(rows["Omar"]["trimean_seconds"], 45.0)

        csv_rows = {
            row["labeler"]: row
            for row in csv.DictReader(io.StringIO(throughput_csv(report)))
        }
        self.assertEqual(csv_rows["Sara"]["trimean_seconds"], "172.5000")
        self.assertEqual(csv_rows["Mona"]["trimean_seconds"], "undefined")
        self.assertEqual(csv_rows["Omar"]["trimean_seconds"], "45.0000")


class ThroughputTrimeanScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        tasks: list[dict[str, object]] = []
        for number, lead_time in enumerate((100, 200, 900), start=1):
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
            "throughput-trimean-batch",
            "classification",
            LABELS,
            "label_studio",
            result,
        )
        self.batch_id = cast(int, batch_id)

    def tearDown(self) -> None:
        self.day.close()

    def test_screen_print_and_csv_same_trimean(self) -> None:
        status, page = self.day.get(f"/batch/{self.batch_id}/throughput")
        self.assertEqual(status, 200)
        for text in ("Trimean seconds", "275.0000", "Tukey"):
            self.assertIn(text, page)

        status, sheet = self.day.get(f"/batch/{self.batch_id}/throughput/print")
        self.assertEqual(status, 200)
        for text in ("Trimean seconds", "275.0000", "Tukey"):
            self.assertIn(text, sheet)

        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_id}/throughput.csv"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual(rows[0]["trimean_seconds"], "275.0000")


if __name__ == "__main__":
    unittest.main()
