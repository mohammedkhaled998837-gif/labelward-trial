"""Calibration and client feedback dated tomorrow are refused.

Hand expectation first: today is the entry date and tomorrow is
today plus one day. A calibration session held tomorrow cannot
already have reached consensus, so recording it is refused by name
and standing stays 0; the same entry dated today stands, 1 of 1
consensus = 100.00%. Client feedback received tomorrow, and
feedback addressed tomorrow, likewise cannot already have
happened: both are refused and no feedback row is saved; feedback
received and addressed today stands as 1 addressed of 1 = 100.00%.
"""

import datetime
import unittest

from labelward.import_csv import parse_csv
from labelward.store_common import StoreError, entry_date
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class FutureActualDatesReader1Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\nc-1,one\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "future-actual-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        self.item_id = self.store.list_items(batch_id)[0]["id"]
        self.today = datetime.date.fromisoformat(entry_date())
        self.tomorrow = (self.today + datetime.timedelta(days=1)).isoformat()

    def tearDown(self) -> None:
        self.day.close()

    def test_calibration_session_tomorrow_refused_today_stands(self) -> None:
        with self.assertRaises(StoreError) as caught:
            self.store.add_calibration_entry(
                self.batch_id,
                "CAL-FUTURE",
                self.tomorrow,
                "Mona",
                self.item_id,
                "consensus",
                "positive",
                "discussed c-1 against the guideline",
                "QA lead",
            )
        self.assertIn(self.tomorrow, str(caught.exception))
        self.assertIn("future", str(caught.exception))
        self.assertEqual(self.store.calibration(self.batch_id)["standing"], 0)

        self.store.add_calibration_entry(
            self.batch_id,
            "CAL-TODAY",
            self.today.isoformat(),
            "Mona",
            self.item_id,
            "consensus",
            "positive",
            "discussed c-1 against the guideline",
            "QA lead",
        )
        report = self.store.calibration(self.batch_id)
        self.assertEqual((report["standing"], report["consensus"]), (1, 1))
        self.assertEqual(str(report["percent_consensus"]), "100.00")

    def test_feedback_received_or_addressed_tomorrow_refused(self) -> None:
        with self.assertRaises(StoreError) as caught:
            self.store.add_client_feedback(
                self.batch_id,
                "CF-FUTURE",
                self.tomorrow,
                "labels flipped",
                "major",
                "open",
                "QA lead",
            )
        self.assertIn(self.tomorrow, str(caught.exception))
        self.assertIn("future", str(caught.exception))

        with self.assertRaises(StoreError) as caught:
            self.store.add_client_feedback(
                self.batch_id,
                "CF-ADDRESSED-FUTURE",
                self.today.isoformat(),
                "labels flipped",
                "major",
                "addressed",
                "QA lead",
                addressed_date=self.tomorrow,
                addressed_by="Sara",
                response="fixed and resent",
            )
        self.assertIn(self.tomorrow, str(caught.exception))
        self.assertIn("future", str(caught.exception))
        self.assertEqual(self.store.client_feedback(self.batch_id)["standing"], 0)

        self.store.add_client_feedback(
            self.batch_id,
            "CF-TODAY",
            self.today.isoformat(),
            "labels flipped",
            "major",
            "addressed",
            "QA lead",
            addressed_date=self.today.isoformat(),
            addressed_by="Sara",
            response="fixed and resent",
        )
        report = self.store.client_feedback(self.batch_id)
        self.assertEqual((report["standing"], report["addressed"]), (1, 1))
        self.assertEqual(str(report["percent_addressed"]), "100.00")


if __name__ == "__main__":
    unittest.main()
