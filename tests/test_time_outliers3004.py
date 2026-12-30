"""Lead-time outliers at the lead's factor over the batch median.

Hand-calculated first: Sara 10/60/60/60/300 s, Omar 60/60/20 s,
Mona 2 answers with no lead_time. Timed sorted 10,20,60,60,60,60,
60,300 (8) -> median 60. Answered 10, timed 8, untimed 2.
Factor 3: slow strictly over 180 -> Sara 300 only (ratio 5.0000);
fast strictly under 20 -> Sara 10 only (ratio 0.1667); Omar 20 is
exactly at the bound and is not an outlier. Factor 5: slow over
300 -> none (300 at the bound); fast under 12 -> the 10.
No factor, or a factor at most 1, is refused by name; nothing is
listed or exported on a guessed factor. No timed answers leaves
the median undefined; a zero median names itself and lists no
rows, so a ratio is never infinite.
"""

import csv
import io
import json
import unittest
from decimal import Decimal

from labelward.importers import parse_label_studio
from labelward.store_common import StoreError
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]
TIMES: dict[str, list[float | None]] = {
    "=Sara": [10, 60, 60, 60, 300],
    "Omar": [60, 60, 20],
    "Mona": [None, None],
}


def annotation(name: str, lead_time: float | None) -> dict[str, object]:
    ann: dict[str, object] = {
        "completed_by_name": name,
        "result": [{"type": "choices", "value": {"choices": ["positive"]}}],
    }
    if lead_time is not None:
        ann["lead_time"] = lead_time
    return ann


def import_batch(day: HttpDay, name: str, times: dict[str, list[float | None]]) -> int:
    tasks: list[dict[str, object]] = []
    number = 0
    for labeler, lead_times in times.items():
        for lead_time in lead_times:
            number += 1
            tasks.append(
                {
                    "id": number,
                    "data": {"text": f"message {number}"},
                    "annotations": [annotation(labeler, lead_time)],
                }
            )
    result = parse_label_studio(json.dumps(tasks), LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = day.store.create_batch_from_import(
        name, "classification", LABELS, "label_studio", result
    )
    assert isinstance(batch_id, int)
    return batch_id


class TimeOutliersTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.batch_id = import_batch(self.day, "outliers-batch", TIMES)

    def tearDown(self) -> None:
        self.day.close()

    def test_factor_over_median_screen_and_csv(self) -> None:
        day, batch_id, store = self.day, self.batch_id, self.store
        _, batch_page = day.get(f"/batch/{batch_id}")
        self.assertIn(f"/batch/{batch_id}/time-outliers", batch_page)

        report = store.time_outliers(batch_id, "3")
        self.assertEqual(report["factor"], Decimal("3"))
        self.assertEqual(report["median_seconds"], Decimal("60"))
        self.assertEqual(
            (report["answered"], report["timed"], report["untimed"]), (10, 8, 2)
        )
        self.assertEqual((report["slow"], report["fast"]), (1, 1))
        self.assertEqual(
            [(r["external_id"], r["direction"]) for r in report["rows"]],
            [("5", "slow"), ("1", "fast")],
        )
        slow, fast = report["rows"]
        self.assertEqual(slow["labeler_name"], "=Sara")
        self.assertEqual(slow["seconds"], Decimal("300"))
        self.assertEqual(f"{slow['ratio']:.4f}", "5.0000")
        self.assertEqual(fast["seconds"], Decimal("10"))
        self.assertEqual(f"{fast['ratio']:.4f}", "0.1667")

        at_five = store.time_outliers(batch_id, "5")
        self.assertEqual((at_five["slow"], at_five["fast"]), (0, 1))
        self.assertEqual([r["external_id"] for r in at_five["rows"]], ["1"])

        # No factor chosen yet: the screen asks, lists nothing.
        status, page = day.get(f"/batch/{batch_id}/time-outliers")
        self.assertEqual(status, 200)
        self.assertIn('name="factor"', page)
        self.assertNotIn("300.0000", page)

        status, page = day.get(f"/batch/{batch_id}/time-outliers?factor=3")
        self.assertEqual(status, 200)
        self.assertIn("60.0000", page)
        self.assertIn("300.0000", page)
        self.assertIn("5.0000", page)
        self.assertIn(f"/batch/{batch_id}/time-outliers.csv?factor=3", page)
        # The exact factor entered travels to the export: rounding
        # 1.00001 to four places would export at 1.0000, a refused
        # and different factor.
        status, page = day.get(f"/batch/{batch_id}/time-outliers?factor=1.00001")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{batch_id}/time-outliers.csv?factor=1.00001", page)

        status, raw, _ = day.request(
            "GET", f"/batch/{batch_id}/time-outliers.csv?factor=3"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["external_id"], "5")
        self.assertEqual(rows[0]["labeler"], "'=Sara")
        self.assertEqual(rows[0]["direction"], "slow")
        self.assertEqual(rows[0]["seconds"], "300.0000")
        self.assertEqual(rows[0]["median_seconds"], "60.0000")
        self.assertEqual(rows[0]["factor"], "3")
        self.assertEqual(rows[0]["ratio_to_median"], "5.0000")
        self.assertEqual(rows[1]["direction"], "fast")
        self.assertEqual(rows[1]["ratio_to_median"], "0.1667")

    def test_factor_refusals_and_undefined_median(self) -> None:
        day, batch_id, store = self.day, self.batch_id, self.store
        for bad in (None, "", "  ", "1", "0.5", "0", "-3", "three", "9" * 30):
            with self.assertRaises(StoreError, msg=repr(bad)):
                store.time_outliers(batch_id, bad)
        status, raw, _ = day.request("GET", f"/batch/{batch_id}/time-outliers.csv")
        self.assertEqual(status, 400)
        self.assertIn(b"factor", raw)
        status, page = day.get(f"/batch/{batch_id}/time-outliers?factor=1")
        self.assertEqual(status, 200)
        self.assertIn("Refused", page)
        self.assertIn("factor", page)

        untimed_id = import_batch(day, "untimed-batch", {"Mona": [None, None]})
        report = store.time_outliers(untimed_id, "3")
        self.assertIsNone(report["median_seconds"])
        self.assertEqual((report["answered"], report["timed"]), (2, 0))
        self.assertEqual(report["rows"], [])
        status, page = day.get(f"/batch/{untimed_id}/time-outliers?factor=3")
        self.assertEqual(status, 200)
        self.assertIn("undefined", page)

        zero_id = import_batch(day, "zero-batch", {"Karl": [0, 0, 600]})
        report = store.time_outliers(zero_id, "3")
        self.assertEqual(report["median_seconds"], Decimal("0"))
        self.assertEqual(report["rows"], [])
        status, page = day.get(f"/batch/{zero_id}/time-outliers?factor=3")
        self.assertEqual(status, 200)
        self.assertIn("median is 0", page)


if __name__ == "__main__":
    unittest.main()
