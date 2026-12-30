"""Median year-archive decisions per actor beside the register.

Hand-calculated first: Alpha5128 archives the issued year,
changes retention, and runs a drill (3 decisions); Beta5128
changes retention (1); Gamma5128 changes retention and runs a
drill (2). Counts sorted 1/2/3, so the median is 2.00 beside
Decisions 6, on the printed register and every CSV row.
Delta5128 then changes retention, drills, changes retention,
and drills again (4 decisions): counts 1/2/3/4, even median
(2+3)/2 = 2.50 beside Decisions 10. Empty register: undefined,
CSV header only.
"""

import csv
import io
import os
import tempfile
import unittest
from fractions import Fraction

from labelward import exporters
from labelward.importers import parse_csv
from labelward.pages.year_archive_decisions_print import (
    median_year_archive_decisions_per_actor,
)
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class YearArchiveMedianDecisions5128Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.sara, _ = self.store.add_labeler("Sara5128")
        self.omar, _ = self.store.add_labeler("Omar5128")

    def tearDown(self) -> None:
        self.day.close()

    def issue_year(self) -> None:
        self.store.set_fiscal_start_month(4, "Lead5128")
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
                project_actor="Lead5128",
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
            exporters.make_delivery(self.store, batch_id, "csv", created_by="Lead5128")
            self.store.issue_period(
                "month",
                f"{year}-{month:02d}",
                issuer="Lead5128",
                issued_date=f"{year}-{month:02d}-28",
                no_note=True,
            )
        for period in ("2027-04", "2027-07", "2027-10", "2028-01"):
            self.store.issue_period(
                "quarter",
                period,
                issuer="Lead5128",
                issued_date="2028-04-05",
                no_note=True,
            )
        self.store.issue_period(
            "year",
            "2027-04",
            issuer="Lead5128",
            issued_date="2028-04-06",
            no_note=True,
        )

    def test_median_beside_register_and_csv(self) -> None:
        day, store = self.day, self.store
        status, sheet = day.get("/periods/archive-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Median year-archive decisions per actor: undefined", sheet)
        status, raw = day.get("/periods/archive-decisions.csv")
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

        self.issue_year()
        with tempfile.TemporaryDirectory(dir=".") as folder:
            archive = store.archive_year(
                "2027-04",
                folder,
                retention_until="2030-04-01",
                actor="Alpha5128",
                note="Year done",
            )
            store.change_archive_retention(
                archive["id"],
                retention_until="2031-05-02",
                actor="Alpha5128",
                reason="legal hold",
            )
            drill = store.drill_archive(
                archive["id"],
                os.path.join(folder, "drill-alpha.sqlite3"),
                actor="Alpha5128",
            )
            self.assertTrue(drill["ok"])
            store.change_archive_retention(
                archive["id"],
                retention_until="2032-06-03",
                actor="Beta5128",
                reason="legal hold",
            )
            store.change_archive_retention(
                archive["id"],
                retention_until="2033-07-04",
                actor="Gamma5128",
                reason="legal hold",
            )
            drill = store.drill_archive(
                archive["id"],
                os.path.join(folder, "drill-gamma.sqlite3"),
                actor="Gamma5128",
            )
            self.assertTrue(drill["ok"])

            status, sheet = day.get("/periods/archive-decisions/print")
            self.assertEqual(status, 200)
            self.assertIn("Decisions 6", sheet)
            self.assertIn("Median year-archive decisions per actor: 2.00", sheet)
            status, raw = day.get("/periods/archive-decisions.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(rows[0][-1], "median_year_archive_decisions_per_actor")
            self.assertEqual([r[-1] for r in rows[1:]], ["2.00"] * 6)

            store.change_archive_retention(
                archive["id"],
                retention_until="2034-08-05",
                actor="Delta5128",
                reason="legal hold",
            )
            drill = store.drill_archive(
                archive["id"],
                os.path.join(folder, "drill-delta1.sqlite3"),
                actor="Delta5128",
            )
            self.assertTrue(drill["ok"])
            store.change_archive_retention(
                archive["id"],
                retention_until="2035-09-06",
                actor="Delta5128",
                reason="legal hold",
            )
            drill = store.drill_archive(
                archive["id"],
                os.path.join(folder, "drill-delta2.sqlite3"),
                actor="Delta5128",
            )
            self.assertTrue(drill["ok"])

            status, sheet = day.get("/periods/archive-decisions/print")
            self.assertEqual(status, 200)
            self.assertIn("Decisions 10", sheet)
            self.assertIn("Median year-archive decisions per actor: 2.50", sheet)
            status, raw = day.get("/periods/archive-decisions.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual([r[-1] for r in rows[1:]], ["2.50"] * 10)

    def test_median_function_unrecorded_actor_outside(self) -> None:
        def entry(actor: str | None) -> dict[str, object]:
            return {"actor": actor}

        self.assertIsNone(median_year_archive_decisions_per_actor([]))
        self.assertIsNone(
            median_year_archive_decisions_per_actor([entry(None), entry("  ")])
        )
        self.assertEqual(
            median_year_archive_decisions_per_actor(
                [entry("Alpha5128"), entry("Alpha5128"), entry(None)]
            ),
            Fraction(2),
        )


if __name__ == "__main__":
    unittest.main()
