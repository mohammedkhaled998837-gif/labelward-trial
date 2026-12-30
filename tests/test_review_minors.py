"""Import-report and delivery-refusal wording.

The all-invalid import report footer mentioned deleting a batch
that was never created; a delivery-blocked refusal landed on the
home page instead of the delivery page.
"""

import pathlib
import unittest
import urllib.parse

from labelward.importers import decode_content, parse_csv
from tests.http_helper import HttpDay
from tests.test_store import import_clean

FIXTURES = pathlib.Path(__file__).resolve().parent.parent / "fixtures"
LABELS = ["positive", "negative", "neutral"]
COLUMNS = {
    "id": "task_id",
    "text": "text",
    "image": "image",
    "label": "existing_label",
    "annotator": "labeler_id",
    "date": "received_date",
}
NAMES = {"11": "Sara", "12": "Omar"}


class ReviewMinorsTest(unittest.TestCase):
    def test_all_invalid_report_footer_mentions_no_batch_deletion(self) -> None:
        day = HttpDay()
        try:
            content = decode_content(
                (FIXTURES / "import-bugs/tasks-all-invalid.csv").read_bytes(),
                "utf-8",
            )
            result = parse_csv(content, LABELS, columns=COLUMNS, annotator_map=NAMES)
            batch_id, report_id = day.store.create_batch_from_import(
                "All invalid", "classification", LABELS, "csv", result
            )
            self.assertIsNone(batch_id)
            status, page = day.get(f"/import-report/{report_id}")
            self.assertEqual(status, 200)
            self.assertIn("Nothing was imported", page)
            self.assertIn("0 imported", page)
            self.assertNotIn("delete the batch", page)
            self.assertNotIn("reverse an import", page)
        finally:
            day.close()

    def test_delivery_blocked_refusal_stays_on_delivery_page(self) -> None:
        day = HttpDay()
        try:
            batch_id, _ = import_clean(day.store)
            # No referer: the refusal must still land on Deliver, not home.
            status, _, location = day.post_form(
                f"/batch/{batch_id}/deliver",
                {"format": "csv", "created_by": "QA lead"},
            )
            if location is None:
                self.fail("expected a redirect Location, got none")
            self.assertIn("err=", location)
            path = urllib.parse.urlparse(location).path
            self.assertEqual(path, f"/batch/{batch_id}/deliver")
            self.assertIn("blocked", urllib.parse.unquote_plus(location).lower())
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
