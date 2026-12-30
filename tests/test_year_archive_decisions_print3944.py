"""Printable year-archive decisions register and CSV.

Hand-calculated first: fiscal year from 2027-04, 12 monthly
batches of 1 task each, Sara3944 and Omar3944 agree positive,
delivered, months + quarters + year issued. Archiving the year
by "=Lead <3944>" with retention until 2030-04-01, changing
retention to 2031-05-02 by Mona3944 (reason "=legal <3944>
hold"), a restore drill by Karim3944 (ok), then deleting the
year with today 2031-05-03 by Dana3944 gives Decisions 4 =
Archived 1 + Retention changed 1 + Drills 1 + Deleted 1, newest
first. The archives register prints current rows only, so the
earlier retention date and who changed it live only here. An
empty register names Decisions 0 and its CSV is the header only.
"""

import csv
import io
import os
import tempfile
import unittest

from labelward import exporters
from labelward.importers import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class YearArchiveDecisionsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.sara, _ = self.store.add_labeler("Sara3944")
        self.omar, _ = self.store.add_labeler("Omar3944")

    def tearDown(self) -> None:
        self.day.close()

    def issue_year(self) -> None:
        self.store.set_fiscal_start_month(4, "Lead3944")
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
                project_actor="Lead3944",
            )
            self.assertIsInstance(batch_id, int)
            self.store.assign_batch(batch_id, [self.sara["id"], self.omar["id"]], 1)
            for labeler in self.store.list_labelers():
                for a in self.store.assignments_for_labeler(labeler["id"]):
                    if a["batch_id"] == batch_id:
                        self.store.submit(
                            a["id"],
                            [
                                {
                                    "label": "positive",
                                    "bbox": None,
                                    "coord": None,
                                }
                            ],
                        )
            exporters.make_delivery(self.store, batch_id, "csv", created_by="Lead3944")
            self.store.issue_period(
                "month",
                f"{year}-{month:02d}",
                issuer="Lead3944",
                issued_date=f"{year}-{month:02d}-28",
                no_note=True,
            )
        for period in ("2027-04", "2027-07", "2027-10", "2028-01"):
            self.store.issue_period(
                "quarter",
                period,
                issuer="Lead3944",
                issued_date="2028-04-05",
                no_note=True,
            )
        self.store.issue_period(
            "year",
            "2027-04",
            issuer="Lead3944",
            issued_date="2028-04-06",
            no_note=True,
        )

    def test_empty_register_named(self) -> None:
        status, sheet = self.day.get("/periods/archive-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable year-archive decisions", sheet)
        self.assertIn("Decisions 0", sheet)
        self.assertIn("No year-archive decision", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        status, raw = self.day.get("/periods/archive-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows,
            [
                [
                    "action",
                    "detail",
                    "by",
                    "when",
                    "median_year_archive_decisions_per_actor",
                ]
            ],
        )

    def test_archive_retention_drill_delete_register(self) -> None:
        self.issue_year()
        with tempfile.TemporaryDirectory(dir=".") as folder:
            archive = self.store.archive_year(
                "2027-04",
                folder,
                retention_until="2030-04-01",
                actor="=Lead <3944>",
                note="Year <done>",
            )
            self.store.change_archive_retention(
                archive["id"],
                retention_until="2031-05-02",
                actor="Mona3944",
                reason="=legal <3944> hold",
            )
            drill = self.store.drill_archive(
                archive["id"],
                os.path.join(folder, "drill-copy.sqlite3"),
                actor="Karim3944",
            )
            self.assertTrue(drill["ok"])
            self.store.delete_year(
                "2027-04",
                typed_period="2027-04",
                reason="Retention passed",
                actor="Dana3944",
                today="2031-05-03",
            )
            # Screen first: the Periods screen links the register.
            status, page = self.day.get("/periods")
            self.assertEqual(status, 200)
            self.assertIn("/periods/archive-decisions/print", page)
            self.assertIn("/periods/archive-decisions.csv", page)

            status, sheet = self.day.get("/periods/archive-decisions/print")
            self.assertEqual(status, 200)
            self.assertIn("Printable year-archive decisions", sheet)
            self.assertIn("Decisions 4", sheet)
            self.assertIn("Archived 1", sheet)
            self.assertIn("Retention changed 1", sheet)
            self.assertIn("Drills 1", sheet)
            self.assertIn("Deleted 1", sheet)
            # The earlier retention date stays on paper.
            self.assertIn("2030-04-01 -&gt; 2031-05-02", sheet)
            self.assertIn("=legal &lt;3944&gt; hold", sheet)
            self.assertIn("=Lead &lt;3944&gt;", sheet)
            # Newest first: Dana, Karim, Mona, =Lead.
            positions = [
                sheet.index(name)
                for name in (
                    "Dana3944",
                    "Karim3944",
                    "Mona3944",
                    "=Lead &lt;3944&gt;",
                )
            ]
            self.assertEqual(positions, sorted(positions))
            for tag in (
                "<form",
                "<input",
                "<button",
                "<select",
                "<textarea",
            ):
                self.assertNotIn(tag, sheet)

            status, raw = self.day.get("/periods/archive-decisions.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(len(rows), 5)
            self.assertEqual(
                rows[0],
                [
                    "action",
                    "detail",
                    "by",
                    "when",
                    "median_year_archive_decisions_per_actor",
                ],
            )
            self.assertEqual([r[4] for r in rows[1:]], ["1.00"] * 4)
            self.assertEqual(
                [r[0] for r in rows[1:]],
                ["deleted", "drill", "retention-changed", "archived"],
            )
            self.assertEqual(
                [r[2] for r in rows[1:]],
                ["Dana3944", "Karim3944", "Mona3944", "'=Lead <3944>"],
            )
            self.assertIn("2030-04-01 -> 2031-05-02", rows[3][1])


if __name__ == "__main__":
    unittest.main()
