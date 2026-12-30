"""Printable archives and tombstones register.

Hand-calculated first: fiscal year from 2027-04, 12 monthly
batches of 1 task each, Sara and Omar agree positive, delivered,
months + quarters + year issued (imported 12). Archiving the
year by "=Lead <x>" with retention until 2030-04-01 gives
archives 1 (2027-04 v1, verified on archive, no drill yet) and
tombstones 0. Deleting the year with today 2030-04-02 gives
archives still 1 and tombstones 1 carrying the same manifest
hash. An empty register names archives 0 and tombstones 0, and
its CSV is the header only.
"""

import csv
import io
import tempfile
import unittest

from labelward import exporters
from labelward.importers import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class ArchivesPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.sara, _ = self.store.add_labeler("Sara")
        self.omar, _ = self.store.add_labeler("Omar")

    def tearDown(self) -> None:
        self.day.close()

    def issue_year(self) -> None:
        self.store.set_fiscal_start_month(4, "Lead")
        months = [(2027, m) for m in range(4, 13)] + [(2028, m) for m in range(1, 4)]
        for year, month in months:
            result = parse_csv("id,text\n1,msg\n", LABELS)
            self.assertFalse(result["errors"])
            batch_id, _ = self.store.create_batch_from_import(
                f"Y {year}-{month:02d}",
                "classification",
                LABELS,
                "csv",
                result,
                recorded_date=f"{year}-{month:02d}-10",
                project_answer="none",
                project_actor="Lead",
            )
            self.assertIsInstance(batch_id, int)
            self.store.assign_batch(batch_id, [self.sara["id"], self.omar["id"]], 1)
            for labeler in self.store.list_labelers():
                for a in self.store.assignments_for_labeler(labeler["id"]):
                    if a["batch_id"] == batch_id:
                        self.store.submit(
                            a["id"],
                            [{"label": "positive", "bbox": None, "coord": None}],
                        )
            exporters.make_delivery(self.store, batch_id, "csv", created_by="Lead")
            self.store.issue_period(
                "month",
                f"{year}-{month:02d}",
                issuer="Lead",
                issued_date=f"{year}-{month:02d}-28",
                no_note=True,
            )
        for period in ("2027-04", "2027-07", "2027-10", "2028-01"):
            self.store.issue_period(
                "quarter",
                period,
                issuer="Lead",
                issued_date="2028-04-05",
                no_note=True,
            )
        self.store.issue_period(
            "year",
            "2027-04",
            issuer="Lead",
            issued_date="2028-04-06",
            no_note=True,
        )

    def test_empty_register_named(self) -> None:
        status, sheet = self.day.get("/periods/archives/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable archives", sheet)
        self.assertIn("Archives 0", sheet)
        self.assertIn("Tombstones 0", sheet)
        self.assertIn("None archived yet", sheet)
        self.assertIn("No year deleted", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        status, raw = self.day.get("/periods/archives.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1)

    def test_archive_then_tombstone_print_and_csv(self) -> None:
        self.issue_year()
        with tempfile.TemporaryDirectory(dir=".") as folder:
            archive = self.store.archive_year(
                "2027-04",
                folder,
                retention_until="2030-04-01",
                actor="=Lead <x>",
                note="Year <done>",
            )
            # Screen first: the Periods register matches the hand
            # calc and links the printable sheet and CSV.
            status, page = self.day.get("/periods")
            self.assertEqual(status, 200)
            self.assertIn("2027-04 v1", page)
            self.assertIn("retention until 2030-04-01", page)
            self.assertIn("/periods/archives/print", page)
            self.assertIn("/periods/archives.csv", page)

            status, sheet = self.day.get("/periods/archives/print")
            self.assertEqual(status, 200)
            self.assertIn("Printable archives", sheet)
            self.assertIn("Archives 1", sheet)
            self.assertIn("Tombstones 0", sheet)
            self.assertIn("2027-04", sheet)
            self.assertIn("v1", sheet)
            self.assertIn("2030-04-01", sheet)
            self.assertIn("verified", sheet)
            self.assertIn("no drill yet", sheet)
            self.assertIn("=Lead &lt;x&gt;", sheet)
            self.assertIn(archive["manifest_sha256"], sheet)
            self.assertIn("No year deleted", sheet)
            for tag in ("<form", "<input", "<button", "<select", "<textarea"):
                self.assertNotIn(tag, sheet)

            status, raw = self.day.get("/periods/archives.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[1][0], "archive")
            self.assertIn("'=Lead <x>", rows[1])
            self.assertIn(archive["manifest_sha256"], rows[1])

            tombstone = self.store.delete_year(
                "2027-04",
                typed_period="2027-04",
                reason="Retention passed <done>",
                actor="Lead",
                today="2030-04-02",
            )
            self.assertEqual(tombstone["manifest_sha256"], archive["manifest_sha256"])
            status, sheet = self.day.get("/periods/archives/print")
            self.assertEqual(status, 200)
            self.assertIn("Archives 1", sheet)
            self.assertIn("Tombstones 1", sheet)
            self.assertIn("Retention passed &lt;done&gt;", sheet)
            self.assertNotIn("No year deleted", sheet)
            status, raw = self.day.get("/periods/archives.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(len(rows), 3)
            self.assertEqual([r[0] for r in rows[1:]], ["archive", "tombstone"])


if __name__ == "__main__":
    unittest.main()
