"""Guideline version per batch and who acknowledged it.

Hand-calculated first: Sara, Omar, and Lina are assigned to the
batch. Version v2 effective 2027-01-10; Sara acknowledged
2027-01-11, Omar is pending, Lina has no acknowledgement recorded:
assigned 3, acknowledged 1, pending 2 named Lina and Omar, share
33.33%. Correcting Omar to acknowledged 2027-01-12 leaves
acknowledged 2, pending Lina only, 66.67%. A newer version =v3
effective 2027-01-20 becomes current with acknowledged 0, pending
3, 0.00%; Sara acknowledging it gives 33.33%. Withdrawing =v3
falls back to v2 at 66.67%; restoring makes =v3 current again.
Withdrawing Sara's =v3 acknowledgement gives 0.00%, restoring
33.33%. No version at all has share undefined, never 0. The
version and the acknowledgement state are the leader's record,
nothing preselected, and no deadline is invented.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from labelward.store_common import StoreError
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class GuidelineVersionTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        rows = "\n".join(f"t-{i},text {i}" for i in range(1, 7))
        result = parse_csv(f"id,text\n{rows}\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "guideline-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        labeler_ids = []
        for name in ("Sara", "Omar", "Lina"):
            labeler, _ = self.store.add_labeler(name)
            labeler_ids.append(labeler["id"])
        self.store.assign_batch(batch_id, labeler_ids, 0)

    def tearDown(self) -> None:
        self.day.close()

    def test_current_version_and_acknowledgement_share(self) -> None:
        store, day, batch_id = self.store, self.day, self.batch_id
        empty = store.guideline_version(batch_id)
        self.assertIsNone(empty["current_version"])
        self.assertIsNone(empty["percent_acknowledged"])
        self.assertEqual(empty["assigned_labelers"], ["Lina", "Omar", "Sara"])

        v2 = store.add_guideline_version(
            batch_id, "v2", "2027-01-10", "Neutral means no opinion", "QA lead"
        )
        store.add_guideline_ack(
            batch_id, v2, "Sara", "acknowledged", "QA lead", ack_date="2027-01-11"
        )
        omar_ack = store.add_guideline_ack(batch_id, v2, "Omar", "pending", "QA lead")
        report = store.guideline_version(batch_id)
        self.assertEqual(report["current_version"], "v2")
        self.assertEqual(
            (report["assigned"], report["acknowledged"], report["pending"]),
            (3, 1, 2),
        )
        self.assertEqual(report["pending_labelers"], ["Lina", "Omar"])
        self.assertEqual(str(report["percent_acknowledged"]), "33.33")

        store.correct_guideline_ack(
            batch_id,
            omar_ack,
            "Omar",
            "acknowledged",
            "read it in the morning standup",
            "QA lead",
            ack_date="2027-01-12",
        )
        report = store.guideline_version(batch_id)
        self.assertEqual((report["acknowledged"], report["pending"]), (2, 1))
        self.assertEqual(report["pending_labelers"], ["Lina"])
        self.assertEqual(str(report["percent_acknowledged"]), "66.67")

        v3 = store.add_guideline_version(
            batch_id, "=v3", "2027-01-20", "Sarcasm is negative", "QA lead"
        )
        report = store.guideline_version(batch_id)
        self.assertEqual(report["current_version"], "=v3")
        self.assertEqual((report["acknowledged"], report["pending"]), (0, 3))
        self.assertEqual(str(report["percent_acknowledged"]), "0.00")
        sara_ack = store.add_guideline_ack(
            batch_id,
            v3,
            "Sara",
            "acknowledged",
            "QA lead",
            ack_date="2027-01-20",
            note="read and confirmed",
        )
        report = store.guideline_version(batch_id)
        self.assertEqual(str(report["percent_acknowledged"]), "33.33")

        store.withdraw_guideline_version(
            batch_id, v3, "sent to the wrong batch", "QA lead"
        )
        report = store.guideline_version(batch_id)
        self.assertEqual(report["current_version"], "v2")
        self.assertEqual(str(report["percent_acknowledged"]), "66.67")
        store.restore_guideline_version(batch_id, v3, "it stands", "QA lead")
        report = store.guideline_version(batch_id)
        self.assertEqual(report["current_version"], "=v3")
        self.assertEqual(str(report["percent_acknowledged"]), "33.33")

        store.withdraw_guideline_ack(
            batch_id, sara_ack, "recorded for the wrong Sara", "QA lead"
        )
        report = store.guideline_version(batch_id)
        self.assertEqual(str(report["percent_acknowledged"]), "0.00")
        store.restore_guideline_ack(batch_id, sara_ack, "it stands", "QA lead")
        report = store.guideline_version(batch_id)
        self.assertEqual(str(report["percent_acknowledged"]), "33.33")

        status, page = day.get(f"/batch/{batch_id}/guideline-version")
        self.assertEqual(status, 200)
        self.assertIn("Guideline version", page)
        self.assertIn("33.33%", page)
        self.assertIn("Lina", page)
        # Acknowledgement state is chosen, never preselected.
        self.assertNotIn('value="acknowledged" selected', page)
        self.assertNotIn('value="pending" selected', page)
        status, batch_page = day.get(f"/batch/{batch_id}")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{batch_id}/guideline-version", batch_page)

        status, raw = day.get(f"/batch/{batch_id}/guideline-version.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertEqual({r["percent_acknowledged"] for r in rows}, {"33.33"})
        self.assertEqual({r["pending"] for r in rows}, {"2"})
        # A formula-shaped version label is escaped in the export.
        self.assertIn("'=v3", {r["version"] for r in rows})

    def test_refusals_name_the_problem_and_save_nothing(self) -> None:
        store, batch_id = self.store, self.batch_id
        v2 = store.add_guideline_version(
            batch_id, "v2", "2027-01-10", "Neutral means no opinion", "QA lead"
        )
        store.add_guideline_ack(
            batch_id, v2, "Sara", "acknowledged", "QA lead", ack_date="2027-01-11"
        )
        bad_versions = [
            ("V2", "2027-01-12", "same label, other case"),
            ("", "2027-01-12", "blank label"),
            ("v9", "", "blank date"),
            ("v9", "2027-01-12", ""),
        ]
        for version, effective, summary in bad_versions:
            with self.assertRaises(StoreError, msg=version):
                store.add_guideline_version(
                    batch_id, version, effective, summary, "QA lead"
                )
        bad_acks = [
            ("Nadia", "pending", {}),  # not assigned to this batch
            ("sara", "pending", {}),  # already standing, other case
            ("Omar", "", {}),
            ("Omar", "read", {}),
            ("Omar", "acknowledged", {}),
            ("Omar", "acknowledged", {"ack_date": "2027-01-09"}),
            ("Omar", "pending", {"ack_date": "2027-01-11"}),
            ("", "pending", {}),
        ]
        for name, state, kw in bad_acks:
            with self.assertRaises(StoreError, msg=(name, state)):
                store.add_guideline_ack(batch_id, v2, name, state, "QA lead", **kw)
        with self.assertRaises(StoreError):
            store.add_guideline_version(999999, "v9", "2027-01-12", "s", "QA lead")
        with self.assertRaises(StoreError):
            store.add_guideline_ack(batch_id, 999999, "Omar", "pending", "QA lead")
        # An acknowledgement cannot be recorded on a withdrawn version.
        v3 = store.add_guideline_version(
            batch_id, "v3", "2027-01-20", "Sarcasm is negative", "QA lead"
        )
        store.withdraw_guideline_version(batch_id, v3, "wrong batch", "QA lead")
        with self.assertRaises(StoreError):
            store.add_guideline_ack(batch_id, v3, "Omar", "pending", "QA lead")
        report = store.guideline_version(batch_id)
        self.assertEqual(report["current_version"], "v2")
        self.assertEqual((report["acknowledged"], report["pending"]), (1, 2))


if __name__ == "__main__":
    unittest.main()
