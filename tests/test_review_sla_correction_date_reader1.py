"""A reviewed packet's correction form carries its reviewed date.

Hand expectation: packet RV-9 ready 2027-02-02, reviewed
2027-02-04 (2 days). Correcting only the reviewer must not force
retyping the reviewed date from memory: the correction form's
reviewed_date input carries 2027-02-04, so submitting it as shown
keeps the recorded date. Before the fix that input was blank, so
choosing "reviewed" refused for a missing date and choosing
"pending" silently erased the recorded reviewed date. The
new-packet form stays blank.
"""

import re
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class ReviewSlaCorrectionDateReader1Test(unittest.TestCase):
    def test_correction_form_carries_reviewed_date(self) -> None:
        day = HttpDay()
        try:
            result = parse_csv("id,text\nt-1,text 1\n", LABELS)
            self.assertFalse(result["errors"])
            batch_id, _ = day.store.create_batch_from_import(
                "sla-date-batch", "classification", LABELS, "csv", result
            )
            assert isinstance(batch_id, int)
            day.store.add_review_sla_entry(
                batch_id,
                "RV-9",
                "2027-02-02",
                "reviewed",
                "Lina",
                "QA lead",
                reviewed_date="2027-02-04",
            )
            status, page = day.get(f"/batch/{batch_id}/review-sla")
            self.assertEqual(status, 200)
            carried = re.findall(r'name="reviewed_date" value="([^"]*)"', page)
            # One correction form carries the recorded date; the
            # new-packet form stays blank.
            self.assertIn("2027-02-04", carried)
            self.assertIn("", carried)
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
