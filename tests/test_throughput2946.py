"""Labeler throughput from recorded lead times.

Hand-calculated first (sheet 2946): Sara 60/120/180/240 s ->
answered 4, timed 4, total 600, mean 150, median 150, 24 tasks/hour.
Omar 30/90 -> answered 2, total 120, mean 60, median 60, 60/hour.
Mona 2 answers with no lead_time -> timed 0, untimed 2, rate
undefined. Karl 0/0 -> timed 2, total 0, rate undefined, never
infinite. Undefined is never shown as 0.
"""

import csv
import io
import json
import unittest

from labelward.importers import parse_label_studio
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]
TIMES: dict[str, list[float | None]] = {
    "Sara": [60, 120, 180, 240],
    "Omar": [30, 90],
    "Mona": [None, None],
    "Karl": [0, 0],
}


def annotation(name: str, lead_time: float | None) -> dict[str, object]:
    ann: dict[str, object] = {
        "completed_by_name": name,
        "result": [{"type": "choices", "value": {"choices": ["positive"]}}],
    }
    if lead_time is not None:
        ann["lead_time"] = lead_time
    return ann


class ThroughputTest(unittest.TestCase):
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
            "throughput-batch", "classification", LABELS, "label_studio", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id

    def tearDown(self) -> None:
        self.day.close()

    def test_rates_median_screen_and_csv(self) -> None:
        day, batch_id, store = self.day, self.batch_id, self.store
        _, batch_page = day.get(f"/batch/{batch_id}")
        self.assertIn(f"/batch/{batch_id}/throughput", batch_page)

        rows = {
            r["labeler_name"]: r for r in store.labeler_throughput(batch_id)["labelers"]
        }
        sara = rows["Sara"]
        self.assertEqual((sara["answered"], sara["timed"], sara["untimed"]), (4, 4, 0))
        self.assertEqual(sara["total_seconds"], 600.0)
        self.assertEqual(sara["mean_seconds"], 150.0)
        self.assertEqual(sara["median_seconds"], 150.0)
        self.assertEqual(sara["tasks_per_hour"], 24.0)
        omar = rows["Omar"]
        self.assertEqual((omar["answered"], omar["timed"]), (2, 2))
        self.assertEqual(omar["total_seconds"], 120.0)
        self.assertEqual(omar["mean_seconds"], 60.0)
        self.assertEqual(omar["median_seconds"], 60.0)
        self.assertEqual(omar["tasks_per_hour"], 60.0)
        mona = rows["Mona"]
        self.assertEqual((mona["answered"], mona["timed"], mona["untimed"]), (2, 0, 2))
        self.assertIsNone(mona["mean_seconds"])
        self.assertIsNone(mona["median_seconds"])
        self.assertIsNone(mona["tasks_per_hour"])
        karl = rows["Karl"]
        self.assertEqual((karl["answered"], karl["timed"]), (2, 2))
        self.assertEqual(karl["total_seconds"], 0.0)
        self.assertEqual(karl["median_seconds"], 0.0)
        self.assertIsNone(karl["tasks_per_hour"])

        status, page = day.get(f"/batch/{batch_id}/throughput")
        self.assertEqual(status, 200)
        self.assertIn("Sara", page)
        self.assertIn("24.0000", page)
        self.assertIn("undefined", page)
        self.assertIn(f"/batch/{batch_id}/throughput.csv", page)

        status, raw, _ = day.request("GET", f"/batch/{batch_id}/throughput.csv")
        self.assertEqual(status, 200)
        csv_rows = {r["labeler"]: r for r in csv.DictReader(io.StringIO(raw.decode()))}
        self.assertEqual(len(csv_rows), 4)
        self.assertEqual(csv_rows["Sara"]["tasks_per_hour"], "24.0000")
        self.assertEqual(csv_rows["Sara"]["median_seconds"], "150.0000")
        self.assertEqual(csv_rows["Mona"]["tasks_per_hour"], "undefined")
        self.assertEqual(csv_rows["Karl"]["tasks_per_hour"], "undefined")
        self.assertEqual(csv_rows["Mona"]["untimed"], "2")


if __name__ == "__main__":
    unittest.main()
