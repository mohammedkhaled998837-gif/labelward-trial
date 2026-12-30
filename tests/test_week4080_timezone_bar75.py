"""Week trial 4080: entry date in the user's timezone, bar 75.00.

Hand first: at 00:30 on 2027-01-01 in Cairo (UTC+2) the UTC clock
still reads 2026-12-31T22:30Z, so a blank recorded date taken from
UTC lands the batch in December; the lead's entry date is
2027-01-01. A quality bar typed 75 reads 75.00% on screen, print,
and CSV, the same two places the money lines keep.
"""

import datetime
import json
import unittest
from zoneinfo import ZoneInfo

from labelward.store_common import entry_date
from tests.http_helper import HttpDay


class Week4080Test(unittest.TestCase):
    def test_entry_date_is_users_local_date(self) -> None:
        moment = datetime.datetime(2026, 12, 31, 22, 30, tzinfo=datetime.timezone.utc)
        self.assertEqual(entry_date(moment, ZoneInfo("Africa/Cairo")), "2027-01-01")

    def test_bar_75_stays_75_00(self) -> None:
        day = HttpDay()
        try:
            tasks = [
                {
                    "id": "T1",
                    "data": {"text": "r1", "received_date": "2026-12-21"},
                    "annotations": [],
                }
            ]
            status, _, _ = day.post_multipart(
                "/import",
                {
                    "batch_name": "week4080",
                    "format": "label_studio",
                    "task_type": "classification",
                    "label_set": "positive\nnegative",
                    "encoding": "utf-8",
                    "text_field": "text",
                    "image_field": "image",
                    "label_from_name": "sentiment",
                    "date_field": "received_date",
                    "annotator_map": "",
                    "date_order": "unambiguous",
                },
                "batch_file",
                "week4080.json",
                json.dumps(tasks).encode(),
            )
            self.assertEqual(status, 303)
            batch_id = day.store.list_batches()[0]["id"]
            status, _, location = day.post_form(
                f"/batch/{batch_id}/quality-bar",
                {"percent": "75", "set_by": "QA lead"},
                referer=f"/batch/{batch_id}",
            )
            self.assertEqual(status, 303)
            self.assertNotIn("err=", location or "")
            for path in (
                f"/batch/{batch_id}",
                f"/batch/{batch_id}/quality-bar/print",
                f"/batch/{batch_id}/quality-bar.csv",
            ):
                status, page = day.get(path)
                self.assertEqual(status, 200, path)
                self.assertIn("75.00%", page, path)
                self.assertNotIn("bar 75%", page, path)
        finally:
            day.close()
