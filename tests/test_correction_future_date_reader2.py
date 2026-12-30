"""A final correction cannot be dated tomorrow.

Hand expectation: today is 2027-01-11. Two tasks, both labelers
agree positive on task 1 and negative on task 2, delivered as
version 1. Correcting task 1 to negative with the correction
recorded date typed as tomorrow 2027-01-12 (the one-day typo at
month closing) is refused naming the date: the final stays
positive, no correction is recorded, and no new delivery version
appears. The same correction dated today 2027-01-11 records, the
final becomes negative, and the correction carries 2027-01-11.
"""

import unittest
from datetime import date
from unittest import mock

from labelward import exporters, store_common
from labelward.importers import parse_csv
from labelward.store import Store
from labelward.store_common import StoreError

LABELS = ["positive", "negative", "neutral"]


def ann(label: str) -> list[dict[str, object]]:
    return [{"label": label, "bbox": None, "coord": None}]


class CorrectionFutureDateTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        sara, _ = self.store.add_labeler("Sara")
        omar, _ = self.store.add_labeler("Omar")
        result = parse_csv("id,text\n1,first\n2,second\n", LABELS)
        assert not result["errors"], result["errors"]
        self.batch, _ = self.store.create_batch_from_import(
            "Correction batch", "classification", LABELS, "csv", result
        )
        self.store.assign_batch(self.batch, [sara["id"], omar["id"]], 2)
        answers = {"1": "positive", "2": "negative"}
        for labeler in (sara, omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                self.store.submit(
                    assignment["id"], ann(answers[assignment["external_id"]])
                )
        self.items = {i["external_id"]: i for i in self.store.list_items(self.batch)}
        exporters.make_delivery(self.store, self.batch, "csv", created_by="Layla")

    def tearDown(self) -> None:
        self.store.close()

    def test_correction_dated_tomorrow_refused_today_records(self) -> None:
        with mock.patch.object(store_common, "today", lambda: date(2027, 1, 11)):
            with self.assertRaises(StoreError) as caught:
                exporters.correct_final(
                    self.store,
                    self.items["1"]["id"],
                    ann("negative"),
                    "client confirmed the label was wrong",
                    "old final read the draft",
                    "Layla",
                    recorded_date="2027-01-12",
                )
            self.assertIn("2027-01-12", str(caught.exception))
            state = self.store.item_state(self.items["1"]["id"])
            self.assertEqual(state["final"]["label"], "positive")
            self.assertEqual(self.store.list_final_corrections(self.batch), [])
            self.assertEqual(len(self.store.list_delivery_versions(self.batch)), 1)

            correction = exporters.correct_final(
                self.store,
                self.items["1"]["id"],
                ann("negative"),
                "client confirmed the label was wrong",
                "old final read the draft",
                "Layla",
                recorded_date="2027-01-11",
            )
            self.assertEqual(correction["recorded_date"], "2027-01-11")
            state = self.store.item_state(self.items["1"]["id"])
            self.assertEqual(state["final"]["label"], "negative")


if __name__ == "__main__":
    unittest.main()
