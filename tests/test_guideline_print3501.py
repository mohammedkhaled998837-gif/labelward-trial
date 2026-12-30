"""Printable guideline version sheet.

Hand-calculated first: Sara, Omar, and Lina are assigned. Version
=v9 effective 2027-02-01 is current; Sara acknowledged 2027-02-02,
Omar is pending, Lina has no acknowledgement: assigned 3,
acknowledged 1, pending 2 named Lina and Omar, share 33.33%.
An older withdrawn version and a withdrawn acknowledgement are
named on the sheet and stay outside the counts. No version at all
has share undefined, never 0.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class GuidelinePrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        rows = "\n".join(f"t-{i},text {i}" for i in range(1, 7))
        result = parse_csv(f"id,text\n{rows}\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "guideline-print", "classification", LABELS, "csv", result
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

    def test_printable_sheet_same_report_as_screen_and_csv(self) -> None:
        store, day, batch_id = self.store, self.day, self.batch_id
        old = store.add_guideline_version(
            batch_id, "v8", "2027-01-15", "Old <rules>", "QA lead"
        )
        gone = store.add_guideline_ack(
            batch_id,
            old,
            "Sara",
            "acknowledged",
            "QA lead",
            ack_date="2027-01-16",
        )
        store.withdraw_guideline_ack(batch_id, gone, "wrong Sara", "QA lead")
        store.withdraw_guideline_version(batch_id, old, "superseded", "QA lead")
        v9 = store.add_guideline_version(
            batch_id,
            "=v9",
            "2027-02-01",
            "Neutral <means> no opinion",
            "QA lead",
        )
        store.add_guideline_ack(
            batch_id,
            v9,
            "Sara",
            "acknowledged",
            "QA lead",
            ack_date="2027-02-02",
            note="read <twice>",
        )
        store.add_guideline_ack(batch_id, v9, "Omar", "pending", "QA lead")
        report = store.guideline_version(batch_id)
        self.assertEqual(
            (report["assigned"], report["acknowledged"], report["pending"]),
            (3, 1, 2),
        )
        self.assertEqual(report["pending_labelers"], ["Lina", "Omar"])
        self.assertEqual(str(report["percent_acknowledged"]), "33.33")

        status, page = day.get(f"/batch/{batch_id}/guideline-version")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{batch_id}/guideline-version/print", page)

        status, sheet = day.get(f"/batch/{batch_id}/guideline-version/print")
        self.assertEqual(status, 200)
        for text in (
            "Printable guideline version",
            "=v9",
            "2027-02-01",
            "Neutral &lt;means&gt; no opinion",
            "33.33%",
            "Lina, Omar",
            "v8",
            "withdrawn",
            "read &lt;twice&gt;",
            "Prepared by / date",
            "Reviewed by / date",
            "@media print",
        ):
            self.assertIn(text, sheet)
        for absent in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(absent, sheet)

        status, raw = day.get(f"/batch/{batch_id}/guideline-version.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertEqual({r["percent_acknowledged"] for r in rows}, {"33.33"})
        self.assertEqual({r["pending"] for r in rows}, {"2"})
        self.assertIn("'=v9", {r["version"] for r in rows})

    def test_empty_archived_and_unknown(self) -> None:
        result = parse_csv("id,text\nE1,one\n", LABELS)
        batch_id, _ = self.store.create_batch_from_import(
            "empty-guideline", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        status, sheet = self.day.get(f"/batch/{batch_id}/guideline-version/print")
        self.assertEqual(status, 200)
        self.assertIn("No guideline version recorded", sheet)
        self.assertIn("undefined", sheet)
        self.assertNotIn("<form", sheet)

        for item in self.store.list_items(batch_id):
            self.store.exclude_item(item["id"], "client withdrew", "QA lead")
        self.store.archive_batch(batch_id, "QA lead", "finished and filed")
        status, sheet = self.day.get(f"/batch/{batch_id}/guideline-version/print")
        self.assertEqual(status, 200)
        self.assertIn("archived", sheet)
        self.assertIn("undefined", sheet)

        status, _ = self.day.get("/batch/999999/guideline-version/print")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
