"""Guideline acknowledgement correction form carries the ack date.

Hand expectation: guideline version v2 effective 2026-12-01, Mona
acknowledged it on 2026-12-03 (two days later) with the note
"read it". Correcting only the note must not force retyping the
acknowledged date from memory -- a blank date is refused for an
acknowledged ack, and a mistyped one silently moves the median
days to acknowledge. The correction form therefore carries the
recorded ack date beside the labeler name and note it already
carries; the record-an-acknowledgement form stays blank and the
state choice stays unpreselected in both forms.
"""

import re
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def _forms(page: str, action_part: str) -> list[str]:
    return [
        match.group(0)
        for match in re.finditer(
            r'<form method="post" action="[^"]*'
            + re.escape(action_part)
            + r'"[^>]*>.*?</form>',
            page,
            re.S,
        )
    ]


class GuidelineAckCorrectionFormDateTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\nc-1,one\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "guideline-ack-form-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        mona, _ = self.store.add_labeler("Mona")
        self.store.assign_batch(batch_id, [mona["id"]], 0)
        version_id = self.store.add_guideline_version(
            batch_id, "v2", "2026-12-01", "clearer examples", "QA lead"
        )
        self.store.add_guideline_ack(
            batch_id,
            version_id,
            "Mona",
            "acknowledged",
            "QA lead",
            ack_date="2026-12-03",
            note="read it",
        )

    def tearDown(self) -> None:
        self.day.close()

    def test_correction_form_carries_ack_date(self) -> None:
        status, page = self.day.get(f"/batch/{self.batch_id}/guideline-version")
        self.assertEqual(status, 200)
        correct = _forms(page, "/correct")
        ack_correct = [f for f in correct if 'name="ack_date"' in f]
        self.assertEqual(len(ack_correct), 1)
        form = ack_correct[0]
        self.assertIn('name="labeler_name" value="Mona"', form)
        self.assertIn('name="note" value="read it"', form)
        self.assertIn('name="ack_date" value="2026-12-03"', form)
        self.assertNotIn("selected", form)
        record = _forms(page, "/ack")
        self.assertEqual(len(record), 1)
        self.assertIn('name="ack_date" value=""', record[0])
        self.assertNotIn("selected", record[0])


if __name__ == "__main__":
    unittest.main()
