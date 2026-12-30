"""Printable lead-time outliers sheet (sheet 3536).

Hand-calculated first: =Sara 10/60/60/60/300 s, Omar 60/60/20 s,
Mona 2 answers with no lead_time. Timed sorted 10,20,60,60,60,60,
60,300 (8) -> median 60. Answered 10, timed 8, untimed 2.
Factor 3: slow strictly over 180 -> task 5 (300 s, ratio 5.0000);
fast strictly under 20 -> task 1 (10 s, ratio 0.1667); Omar's 20
is exactly at the bound and is not an outlier. No factor, or a
factor at most 1: print refuses by name like the CSV, no default
factor invented.
"""

import csv
import io
import json
import unittest

from labelward.importers import parse_label_studio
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


class TimeOutliersPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.batch_id = import_batch(self.day, "<outliers-3536>", TIMES)

    def tearDown(self) -> None:
        self.day.close()

    def test_print_sheet_same_numbers_no_form(self) -> None:
        day, batch_id = self.day, self.batch_id
        status, page = day.get(f"/batch/{batch_id}/time-outliers?factor=3")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{batch_id}/time-outliers/print?factor=3", page)

        status, sheet = day.get(f"/batch/{batch_id}/time-outliers/print?factor=3")
        self.assertEqual(status, 200)
        for text in (
            "Printable lead-time outliers",
            "&lt;outliers-3536&gt;",
            "answered 10",
            "timed 8",
            "no recorded time 2",
            "60.0000",
            "factor 3",
            "slow 1",
            "fast 1",
            "300.0000",
            "5.0000",
            "10.0000",
            "0.1667",
            "=Sara",
            "Prepared by / date",
            "Reviewed by / date",
            "@media print",
        ):
            self.assertIn(text, sheet)
        self.assertNotIn("<outliers-3536>", sheet)
        for absent in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(absent, sheet)

        # Same numbers as the CSV of the same report.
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

    def test_refusals_undefined_zero_archived_unknown(self) -> None:
        day, batch_id = self.day, self.batch_id
        # No factor chosen, or a factor at most 1: refused by name,
        # nothing printed at a guessed factor.
        for suffix in ("", "?factor=", "?factor=1", "?factor=0.5", "?factor=three"):
            status, raw, _ = day.request(
                "GET", f"/batch/{batch_id}/time-outliers/print{suffix}"
            )
            self.assertEqual(status, 400, suffix)
            self.assertIn("factor", raw.decode())

        untimed_id = import_batch(day, "untimed-3536", {"Mona": [None, None]})
        status, sheet = day.get(f"/batch/{untimed_id}/time-outliers/print?factor=3")
        self.assertEqual(status, 200)
        self.assertIn("undefined", sheet)
        self.assertIn("answered 2", sheet)
        self.assertNotIn("<form", sheet)

        zero_id = import_batch(day, "zero-3536", {"Karl": [0, 0, 600]})
        status, sheet = day.get(f"/batch/{zero_id}/time-outliers/print?factor=3")
        self.assertEqual(status, 200)
        self.assertIn("median is 0", sheet)
        self.assertNotIn("<form", sheet)

        for item in self.store.list_items(batch_id):
            self.store.exclude_item(item["id"], "client withdrew", "QA lead")
        self.store.archive_batch(batch_id, "QA lead", "finished and filed")
        status, sheet = day.get(f"/batch/{batch_id}/time-outliers/print?factor=3")
        self.assertEqual(status, 200)
        self.assertIn("archived", sheet)

        status, _ = day.get("/batch/999999/time-outliers/print?factor=3")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
