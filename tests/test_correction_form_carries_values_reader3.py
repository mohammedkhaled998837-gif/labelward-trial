"""Correction forms carry the recorded values they correct.

Hand expectation: a calibration entry recorded as session CAL-9,
2027-01-15, facilitator Mona Facilitator, consensus positive, note
"note text here" shows those exact values in its correction form,
so correcting one field cannot silently rewrite the others from a
blank form. An addressed client-feedback item likewise carries its
addressed date 2027-01-16, addressed-by Sara Answerer, and response
"response text here" in its correction form. The new-entry forms
stay blank: nothing is preselected for a new record.
"""

import re
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def _correct_form(page: str) -> str:
    match = re.search(
        r'<form method="post" action="[^"]*/correct".*?</form>', page, re.S
    )
    assert match is not None
    return match.group(0)


class CorrectionFormCarriesValuesTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\nc-1,one\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "correction-form-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id

    def tearDown(self) -> None:
        self.day.close()

    def test_correction_forms_carry_recorded_values(self) -> None:
        store, day, batch_id = self.store, self.day, self.batch_id
        item_id = store.list_items(batch_id)[0]["id"]
        store.add_calibration_entry(
            batch_id,
            "CAL-9",
            "2027-01-15",
            "Mona Facilitator",
            item_id,
            "consensus",
            "positive",
            "note text here",
            "QA lead",
        )
        store.add_client_feedback(
            batch_id,
            "CF-9",
            "2027-01-15",
            "summary",
            "major",
            "addressed",
            "QA lead",
            addressed_date="2027-01-16",
            addressed_by="Sara Answerer",
            response="response text here",
        )

        status, page = day.get(f"/batch/{batch_id}/calibration")
        self.assertEqual(status, 200)
        form = _correct_form(page)
        for value in (
            "CAL-9",
            "2027-01-15",
            "Mona Facilitator",
            "positive",
            "note text here",
        ):
            self.assertIn(f'value="{value}"', form)

        status, page = day.get(f"/batch/{batch_id}/client-feedback")
        self.assertEqual(status, 200)
        form = _correct_form(page)
        for value in ("2027-01-16", "Sara Answerer", "response text here"):
            self.assertIn(f'value="{value}"', form)


if __name__ == "__main__":
    unittest.main()
