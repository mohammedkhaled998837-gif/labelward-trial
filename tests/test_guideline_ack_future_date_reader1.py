"""A guideline acknowledgement dated tomorrow is refused.

Hand expectation first: Sara and Omar are assigned (2). The
version is effective today. Sara acknowledging it tomorrow cannot
already have happened, so recording it is refused naming the date
and acknowledged stays 0 of 2 = 0.00%, both pending. Sara
acknowledging today stands: 1 of 2 = 50.00%, Omar pending.
Correcting Sara's acknowledgement to tomorrow is likewise refused
and the standing 1 of 2 = 50.00% is unchanged.
"""

import datetime
import unittest

from labelward.import_csv import parse_csv
from labelward.store_common import StoreError, entry_date
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class GuidelineAckFutureDateReader1Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\ng-1,one\ng-2,two\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "guideline-ack-future-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        labeler_ids = []
        for name in ("Sara", "Omar"):
            labeler, _ = self.store.add_labeler(name)
            labeler_ids.append(labeler["id"])
        self.store.assign_batch(batch_id, labeler_ids, 0)
        self.today = datetime.date.fromisoformat(entry_date())
        self.tomorrow = (self.today + datetime.timedelta(days=1)).isoformat()
        self.version_id = self.store.add_guideline_version(
            batch_id,
            "v1",
            self.today.isoformat(),
            "Neutral means no opinion",
            "QA lead",
        )

    def tearDown(self) -> None:
        self.day.close()

    def test_acknowledged_tomorrow_refused_today_stands(self) -> None:
        with self.assertRaises(StoreError) as caught:
            self.store.add_guideline_ack(
                self.batch_id,
                self.version_id,
                "Sara",
                "acknowledged",
                "QA lead",
                ack_date=self.tomorrow,
            )
        self.assertIn(self.tomorrow, str(caught.exception))
        self.assertIn("future", str(caught.exception))
        report = self.store.guideline_version(self.batch_id)
        self.assertEqual(
            (report["assigned"], report["acknowledged"], report["pending"]),
            (2, 0, 2),
        )
        self.assertEqual(str(report["percent_acknowledged"]), "0.00")

        ack_id = self.store.add_guideline_ack(
            self.batch_id,
            self.version_id,
            "Sara",
            "acknowledged",
            "QA lead",
            ack_date=self.today.isoformat(),
        )
        report = self.store.guideline_version(self.batch_id)
        self.assertEqual(
            (report["assigned"], report["acknowledged"], report["pending"]),
            (2, 1, 1),
        )
        self.assertEqual(report["pending_labelers"], ["Omar"])
        self.assertEqual(str(report["percent_acknowledged"]), "50.00")

        with self.assertRaises(StoreError) as caught:
            self.store.correct_guideline_ack(
                self.batch_id,
                ack_id,
                "Sara",
                "acknowledged",
                "date typed from the standup note",
                "QA lead",
                ack_date=self.tomorrow,
            )
        self.assertIn(self.tomorrow, str(caught.exception))
        self.assertIn("future", str(caught.exception))
        report = self.store.guideline_version(self.batch_id)
        self.assertEqual(
            (report["assigned"], report["acknowledged"], report["pending"]),
            (2, 1, 1),
        )
        self.assertEqual(str(report["percent_acknowledged"]), "50.00")


if __name__ == "__main__":
    unittest.main()
