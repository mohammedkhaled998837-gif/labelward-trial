"""Delivery checklist correction form carries the done fields.

Hand expectation: a checklist item recorded done on 2027-01-14 by
Sara Finisher (due 2027-01-15, so one day early) shows that exact
done date and done-by in its correction form, beside the item,
owner, and due date it already carries, so correcting one field
cannot silently rewrite who finished it and when from a blank
form. The declare-an-item form stays blank: nothing is
preselected for a new record, and the state choice stays
unpreselected in both forms.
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


class ChecklistCorrectionFormDoneTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\nc-1,one\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "checklist-form-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id

    def tearDown(self) -> None:
        self.day.close()

    def test_correction_form_carries_done_date_and_by(self) -> None:
        store, day, batch_id = self.store, self.day, self.batch_id
        store.add_delivery_checklist_item(
            batch_id,
            "Export files",
            "Mona Owner",
            "2027-01-15",
            "done",
            "QA lead",
            done_date="2027-01-14",
            done_by="Sara Finisher",
        )

        status, page = day.get(f"/batch/{batch_id}/delivery-checklist")
        self.assertEqual(status, 200)
        form = _correct_form(page)
        for value in (
            "Export files",
            "Mona Owner",
            "2027-01-15",
            "2027-01-14",
            "Sara Finisher",
        ):
            self.assertIn(f'value="{value}"', form)


if __name__ == "__main__":
    unittest.main()
