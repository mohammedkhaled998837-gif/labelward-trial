"""Median days to finish span review beside the done share.

Hand-calculated first: standing done entries finished 3 and 1 days
after assignment (assigned 2027-01-10, done 2027-01-13 and
2027-01-11), so the sorted finish times are 1, 3 and the median is
(1 + 3) / 2 = 2.0 days beside a done share of 2/3 = 66.67%. The
open entry has no finish time and stays out. Three finish times
1, 3, 10 give the middle value 3.0. Nothing done is undefined,
never 0; done the same day is a real 0.0. A withdrawn done entry
stays out of the median.
"""

import csv
import io
import json
import unittest

from labelward.span_review import SpanReviewRow, span_review_csv, span_review_summary
from tests.http_helper import HttpDay
from tests.test_span_review3220 import TASKS


def row(
    entry_id: int,
    assigned: str,
    state: str,
    done: str | None,
    withdrawn: bool = False,
) -> SpanReviewRow:
    return {
        "id": entry_id,
        "item_id": entry_id,
        "external_id": f"t-{entry_id}",
        "answers": "Sara: positive[0,5]",
        "reviewer": "Mona",
        "assigned_date": assigned,
        "note": "check boundary",
        "state": state,
        "done_date": done,
        "done_by": "Mona" if done else None,
        "done_note": "checked" if done else None,
        "withdrawn": withdrawn,
    }


class SpanMedianFinishTest(unittest.TestCase):
    def test_median_finish_days_hand_examples(self) -> None:
        report = span_review_summary(
            [],
            [
                row(1, "2027-01-10", "done", "2027-01-13"),
                row(2, "2027-01-10", "done", "2027-01-11"),
                row(3, "2027-01-10", "open", None),
                row(4, "2027-01-10", "done", "2027-04-20", withdrawn=True),
            ],
        )
        self.assertEqual(str(report["median_days_to_finish"]), "2.0")
        self.assertEqual(str(report["percent_done"]), "66.67")
        rows = list(csv.DictReader(io.StringIO(span_review_csv(report))))
        self.assertEqual({r["median_days_to_finish"] for r in rows}, {"2.0"})

        odd = span_review_summary(
            [],
            [
                row(1, "2027-01-10", "done", "2027-01-11"),
                row(2, "2027-01-10", "done", "2027-01-13"),
                row(3, "2027-01-10", "done", "2027-01-20"),
            ],
        )
        self.assertEqual(str(odd["median_days_to_finish"]), "3.0")

        nothing_done = span_review_summary([], [row(1, "2027-01-10", "open", None)])
        self.assertIsNone(nothing_done["median_days_to_finish"])
        rows = list(csv.DictReader(io.StringIO(span_review_csv(nothing_done))))
        self.assertEqual({r["median_days_to_finish"] for r in rows}, {""})

        same_day = span_review_summary([], [row(1, "2027-01-10", "done", "2027-01-10")])
        self.assertEqual(str(same_day["median_days_to_finish"]), "0.0")

    def test_screen_and_print_carry_the_median(self) -> None:
        day = HttpDay()
        try:
            status, _, location = day.post_multipart(
                "/import",
                {
                    "batch_name": "span-median",
                    "format": "label_studio",
                    "task_type": "classification",
                    "label_set": "positive\nnegative",
                    "encoding": "utf-8",
                    "text_field": "text",
                    "image_field": "image",
                    "label_from_name": "",
                    "date_field": "received_date",
                    "annotator_map": "",
                    "date_order": "unambiguous",
                },
                "batch_file",
                "spans.json",
                json.dumps(TASKS).encode(),
            )
            self.assertEqual(status, 303, location)
            batch_id = day.store.list_batches()[0]["id"]
            items = {r["external_id"]: r["id"] for r in day.store.list_items(batch_id)}
            day.store.add_span_review_item(
                batch_id,
                items["1"],
                "Mona",
                "2027-01-10",
                "check boundary",
                "done",
                "QA lead",
                done_date="2027-01-13",
                done_by="Mona",
                done_note="checked",
            )
            day.store.add_span_review_item(
                batch_id,
                items["4"],
                "Lina",
                "2027-01-10",
                "check label",
                "done",
                "QA lead",
                done_date="2027-01-11",
                done_by="Lina",
                done_note="checked",
            )
            status, page = day.get(f"/batch/{batch_id}/span-review")
            self.assertEqual(status, 200)
            self.assertIn("median 2.0 days to finish", page)
            status, page = day.get(f"/batch/{batch_id}/span-review/print")
            self.assertEqual(status, 200)
            self.assertIn("Median days to finish", page)
            self.assertIn("2.0", page)
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
