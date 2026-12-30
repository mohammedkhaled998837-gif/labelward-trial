"""Next month after year issue: left-date naming.

Example: Omar recorded left 2028-03-31; assigning him to the
April 2028 batch is refused naming that recorded date, not the
entry timestamp.
"""

import unittest
import urllib.parse

from tests.http_helper import HttpDay


class NextMonthLeftDateTest(unittest.TestCase):
    def test_assignment_refusal_names_recorded_left_date(self) -> None:
        day = HttpDay()
        try:
            day.post_form("/labelers", {"name": "Omar", "joined_date": "2027-04-01"})
            omar = day.store.list_labelers()[0]
            day.post_form(
                f"/labelers/{omar['id']}/left",
                {
                    "reason": "contract ended",
                    "recorded_by": "Lead",
                    "left_date": "2028-03-31",
                },
            )
            status, _, location = day.post_multipart(
                "/import",
                {
                    "batch_name": "next-2028-04",
                    "format": "csv",
                    "task_type": "classification",
                    "label_set": "positive\nnegative\nneutral",
                    "encoding": "utf-8",
                    "recorded_date": "2028-04-15",
                    "delimiter": "auto",
                    "date_order": "unambiguous",
                    "col_id": "id",
                    "col_text": "text",
                    "col_image": "image",
                    "col_label": "label",
                    "col_annotator": "annotator",
                    "col_date": "",
                },
                "batch_file",
                "next.csv",
                b"id,text\n1,hello\n",
            )
            self.assertEqual(status, 303)
            batch = day.store.list_batches()[0]
            status, _, location = day.post_form(
                f"/batch/{batch['id']}/assign",
                {"labeler_id": [str(omar["id"])], "overlap_count": "1"},
                referer=f"/batch/{batch['id']}",
            )
            message = urllib.parse.unquote_plus(location or "")
            self.assertIn("err=", message)
            self.assertIn("2028-03-31", message)
            self.assertIn("contract ended", message)
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
