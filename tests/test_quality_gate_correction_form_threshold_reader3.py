"""Quality gate correction form carries the recorded threshold.

Hand example (real-day, editing after approval): the lead set an
agreement gate at 92.5% by Sara Lead, then only needs to record
why it stands. The correction form must carry the recorded
threshold 92.5 so correcting anything else never forces retyping
it from memory -- a retyping typo silently moves the pass/fail
bar. The basis choice stays unpreselected, and the set-a-gate
form stays blank.
"""

import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class QualityGateCorrectionFormTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()

    def tearDown(self) -> None:
        self.day.close()

    def test_correction_form_carries_threshold(self) -> None:
        day = self.day
        result = parse_csv("id,text\nt-1,one\n", LABELS)
        batch_id, _ = day.store.create_batch_from_import(
            "gate-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        day.store.add_quality_gate(batch_id, "agreement", "92.5", "Sara Lead")

        status, page = day.get(f"/batch/{batch_id}/quality-gate")
        self.assertEqual(status, 200)
        # Correction form carries the recorded threshold exactly.
        self.assertIn('name="threshold" required value="92.5"', page)
        # Basis stays unpreselected; no option is chosen for the lead.
        self.assertNotIn(" selected", page)
        # The set-a-gate form stays blank: exactly one threshold
        # input carries a value, the other carries none.
        self.assertEqual(page.count('name="threshold"'), 2)
        self.assertEqual(page.count('name="threshold" required value='), 1)


if __name__ == "__main__":
    unittest.main()
