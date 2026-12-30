"""Drill share of year archives beside the archives register.

Hand-calculated first: 3 of 4 archives with a recorded restore
drill is 75.00%; 1 of 160 is 0.625%, shown 0.63% half-up; no
archive is undefined, never 0; archives with no drill yet are a
true 0.00%. On screen, one archived year with no drill shows
0.00%, and after its restore drill it shows 100.00% on the
Periods screen, the printable register and every CSV row. No
drill-share target is imposed.
"""

import csv
import io
import os
import tempfile
import unittest
from decimal import Decimal
from typing import cast

from labelward import exporters
from labelward.importers import parse_csv
from labelward.pages.archives_print import archive_drill_share_percent
from labelward.store_projects_archive_types import ArchiveRow
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def _archive(drilled: bool) -> ArchiveRow:
    return cast(
        ArchiveRow,
        {"drill_at": "2028-04-07T00:00:00+00:00" if drilled else None},
    )


class ArchiveDrillShareTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.sara, _ = self.store.add_labeler("Sara")
        self.omar, _ = self.store.add_labeler("Omar")

    def tearDown(self) -> None:
        self.day.close()

    def test_share_hand_values(self) -> None:
        self.assertIsNone(archive_drill_share_percent([]))
        self.assertEqual(
            archive_drill_share_percent([_archive(False), _archive(False)]),
            Decimal("0.00"),
        )
        self.assertEqual(
            archive_drill_share_percent(
                [_archive(True), _archive(True), _archive(True), _archive(False)]
            ),
            Decimal("75.00"),
        )
        self.assertEqual(
            archive_drill_share_percent([_archive(True)] + [_archive(False)] * 159),
            Decimal("0.63"),
        )

    def _issue_year(self) -> None:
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
            assert isinstance(batch_id, int)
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
                "quarter", period, issuer="Lead", issued_date="2028-04-05", no_note=True
            )
        self.store.issue_period(
            "year", "2027-04", issuer="Lead", issued_date="2028-04-06", no_note=True
        )

    def test_drill_share_screen_print_and_csv(self) -> None:
        day = self.day
        status, page = day.get("/periods")
        self.assertEqual(status, 200)
        self.assertIn("Drill share: undefined", page)
        status, sheet = day.get("/periods/archives/print")
        self.assertEqual(status, 200)
        self.assertIn("drill share undefined", sheet)
        status, raw = day.get("/periods/archives.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1)
        self.assertIn("drill_share_percent", rows[0])

        self._issue_year()
        with tempfile.TemporaryDirectory(dir=".") as folder:
            archive = self.store.archive_year(
                "2027-04",
                folder,
                retention_until="2030-04-01",
                actor="Lead",
                note="",
            )
            # One archive, no drill yet: a true 0.00%.
            status, page = day.get("/periods")
            self.assertEqual(status, 200)
            self.assertIn("Drill share: 0.00%", page)
            status, sheet = day.get("/periods/archives/print")
            self.assertEqual(status, 200)
            self.assertIn("drill share 0.00%", sheet)
            status, raw = day.get("/periods/archives.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[1][rows[0].index("drill_share_percent")], "0.00")

            self.store.drill_archive(
                archive["id"], os.path.join(folder, "drill-copy"), "Lead"
            )
            # The only archive now has a recorded drill: 100.00%.
            status, page = day.get("/periods")
            self.assertEqual(status, 200)
            self.assertIn("Drill share: 100.00%", page)
            status, sheet = day.get("/periods/archives/print")
            self.assertEqual(status, 200)
            self.assertIn("drill share 100.00%", sheet)
            status, raw = day.get("/periods/archives.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(rows[1][rows[0].index("drill_share_percent")], "100.00")


if __name__ == "__main__":
    unittest.main()
