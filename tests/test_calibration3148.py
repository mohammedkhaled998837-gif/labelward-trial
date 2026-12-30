"""Calibration session consensus and open discussion per batch.

Hand-calculated first: four discussed tasks, CAL-1 covering c-1/c-2/c-3
and CAL-2 covering c-4; c-1 and c-4 reached consensus, c-2 and c-3 are
still discussing. Standing 4, consensus 2, discussing 2, consensus
share 50.00%, sessions 2, discussing tasks c-2 and c-3. Correcting c-2
to consensus gives 3 of 4 = 75.00%. Withdrawing c-4 gives standing 3,
consensus 2 = 66.67%, withdrawn 1; restoring returns 75.00%. No
entries at all has share undefined, never zero.
"""

import csv
import io
import unittest
from collections.abc import Callable

from labelward.import_csv import parse_csv
from labelward.store_common import StoreError
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class CalibrationTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\nc-1,one\nc-2,two\nc-3,three\nc-4,four\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "calibration-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        self.items = {
            row["external_id"]: row["id"] for row in self.store.list_items(batch_id)
        }

    def tearDown(self) -> None:
        self.day.close()

    def add(
        self, external: str, outcome: str, ref: str = "CAL-1", label: str = ""
    ) -> int:
        return int(
            self.store.add_calibration_entry(
                self.batch_id,
                ref,
                "2027-01-15",
                "=Mona",
                self.items[external],
                outcome,
                label or None,
                f"discussed {external} against the guideline",
                "QA lead",
            )
        )

    def test_consensus_counts_and_share(self) -> None:
        store, day, batch_id = self.store, self.day, self.batch_id
        empty = store.calibration(batch_id)
        self.assertEqual(empty["standing"], 0)
        self.assertIsNone(empty["percent_consensus"])

        self.add("c-1", "consensus", label="positive")
        c2 = self.add("c-2", "discussing")
        self.add("c-3", "discussing")
        c4 = self.add("c-4", "consensus", ref="CAL-2", label="negative")
        report = store.calibration(batch_id)
        self.assertEqual(
            (report["standing"], report["consensus"], report["discussing"]),
            (4, 2, 2),
        )
        self.assertEqual(str(report["percent_consensus"]), "50.00")
        self.assertEqual(report["sessions"], 2)
        self.assertEqual(report["discussing_items"], ["c-2", "c-3"])

        store.correct_calibration_entry(
            batch_id,
            c2,
            "CAL-1",
            "2027-01-15",
            "=Mona",
            self.items["c-2"],
            "consensus",
            "negative",
            "agreed after the example round",
            "example settled it",
            "QA lead",
        )
        report = store.calibration(batch_id)
        self.assertEqual(str(report["percent_consensus"]), "75.00")
        self.assertEqual(report["discussing_items"], ["c-3"])

        store.withdraw_calibration_entry(batch_id, c4, "wrong session", "QA lead")
        report = store.calibration(batch_id)
        self.assertEqual((report["standing"], report["withdrawn"]), (3, 1))
        self.assertEqual(str(report["percent_consensus"]), "66.67")
        store.restore_calibration_entry(batch_id, c4, "session confirmed", "QA lead")
        report = store.calibration(batch_id)
        self.assertEqual(str(report["percent_consensus"]), "75.00")

        status, page = day.get(f"/batch/{batch_id}/calibration")
        self.assertEqual(status, 200)
        self.assertIn("Calibration", page)
        self.assertIn("75.00%", page)
        self.assertIn("c-3", page)
        status, raw = day.get(f"/batch/{batch_id}/calibration.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 5)
        self.assertIn("'=Mona", raw)
        self.assertIn("75.00", raw)

    def test_refusals_save_nothing(self) -> None:
        store, batch_id = self.store, self.batch_id
        self.add("c-1", "consensus", label="positive")
        bad_calls: list[Callable[[], object]] = [
            # same session + task again, reference in other case
            lambda: self.add("c-1", "discussing", ref="cal-1"),
            # consensus without the agreed label
            lambda: self.add("c-2", "consensus"),
            # discussing carrying an agreed label
            lambda: self.add("c-2", "discussing", label="positive"),
            # outcome not chosen
            lambda: self.add("c-2", ""),
            # task from no batch
            lambda: store.add_calibration_entry(
                batch_id,
                "CAL-9",
                "2027-01-15",
                "Mona",
                999999,
                "discussing",
                None,
                "note",
                "QA lead",
            ),
        ]
        for call in bad_calls:
            with self.assertRaises(StoreError):
                call()
        self.assertEqual(store.calibration(batch_id)["standing"], 1)

    def test_archived_batch_refuses_calibration_writes(self) -> None:
        # All 4 tasks excluded = finished, so the batch may archive;
        # while archived calibration writes are refused naming the
        # archive and standing stays 0; after restore adding works.
        for item in self.store.list_items(self.batch_id):
            self.store.exclude_item(item["id"], "not usable", "QA lead")
        self.store.archive_batch(self.batch_id, "QA lead", "closed")
        with self.assertRaisesRegex(StoreError, "archived"):
            self.add("c-1", "discussing")
        self.assertEqual(self.store.calibration(self.batch_id)["standing"], 0)
        self.store.restore_batch(self.batch_id, "QA lead", "reopen")
        self.add("c-1", "discussing")
        self.assertEqual(self.store.calibration(self.batch_id)["standing"], 1)


if __name__ == "__main__":
    unittest.main()
