"""Median days to acknowledge the current guideline version.

Hand-calculated first: version v2 effective 2027-01-10. Sara
acknowledged 2027-01-11 (1 day), Omar 2027-01-13 (3 days), Lina
2027-01-20 (10 days), Karl still pending: median of 1, 3, 10 is
3.00 beside acknowledged share 3/4 = 75.00%. Karl acknowledging
2027-01-14 (4 days) gives 1, 3, 4, 10, median (3 + 4) / 2 =
3.50. Withdrawing Lina's acknowledgement leaves 1, 3, 4, median
3.00. No version, and a version nobody acknowledged yet, have the
median undefined, never 0; no acknowledgement deadline is
invented.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class GuidelineMedianAckTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        rows = "\n".join(f"t-{i},text {i}" for i in range(1, 7))
        result = parse_csv(f"id,text\n{rows}\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "guideline-median-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        labeler_ids = []
        for name in ("Sara", "Omar", "Lina", "Karl"):
            labeler, _ = self.store.add_labeler(name)
            labeler_ids.append(labeler["id"])
        self.store.assign_batch(batch_id, labeler_ids, 0)

    def tearDown(self) -> None:
        self.day.close()

    def test_median_days_beside_acknowledged_share(self) -> None:
        store, day, batch_id = self.store, self.day, self.batch_id
        empty = store.guideline_version(batch_id)
        self.assertIsNone(empty["median_days_to_acknowledge"])

        v2 = store.add_guideline_version(
            batch_id, "v2", "2027-01-10", "Neutral means no opinion", "QA lead"
        )
        report = store.guideline_version(batch_id)
        self.assertIsNone(report["median_days_to_acknowledge"])

        store.add_guideline_ack(
            batch_id, v2, "Sara", "acknowledged", "QA lead", ack_date="2027-01-11"
        )
        store.add_guideline_ack(
            batch_id, v2, "Omar", "acknowledged", "QA lead", ack_date="2027-01-13"
        )
        lina_ack = store.add_guideline_ack(
            batch_id, v2, "Lina", "acknowledged", "QA lead", ack_date="2027-01-20"
        )
        report = store.guideline_version(batch_id)
        self.assertEqual(str(report["percent_acknowledged"]), "75.00")
        self.assertEqual(str(report["median_days_to_acknowledge"]), "3.00")

        store.add_guideline_ack(
            batch_id, v2, "Karl", "acknowledged", "QA lead", ack_date="2027-01-14"
        )
        report = store.guideline_version(batch_id)
        self.assertEqual(str(report["median_days_to_acknowledge"]), "3.50")

        store.withdraw_guideline_ack(
            batch_id, lina_ack, "recorded for the wrong Lina", "QA lead"
        )
        report = store.guideline_version(batch_id)
        self.assertEqual(str(report["median_days_to_acknowledge"]), "3.00")

        status, page = day.get(f"/batch/{batch_id}/guideline-version")
        self.assertEqual(status, 200)
        self.assertIn("median days to acknowledge 3.00", page)
        status, printed = day.get(f"/batch/{batch_id}/guideline-version/print")
        self.assertEqual(status, 200)
        self.assertIn("median days to acknowledge 3.00", printed)

        status, raw = day.get(f"/batch/{batch_id}/guideline-version.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertEqual({r["median_days_to_acknowledge"] for r in rows}, {"3.00"})


if __name__ == "__main__":
    unittest.main()
