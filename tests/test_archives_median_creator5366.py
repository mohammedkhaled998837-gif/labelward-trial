"""Median archives per named creator beside the archives register.

Hand-calculated first: Alpha5366 archives 3 versions, Beta5366 1
and Gamma5366 2, counts sorted 1/2/3, so the median is 2.00 beside
Archives 6 on the Periods screen, the printable register and every
CSV row. Adding Delta5366 with 4 archives makes counts 1/2/3/4 and
the even median (2+3)/2 = 2.50 beside Archives 10. With no archive
the median is undefined, never 0, and the CSV is header only. A
creator with no archive is not invented as a zero, and no typical
archive count is invented.
"""

import csv
import io
import tempfile
import unittest
from fractions import Fraction
from typing import cast

from labelward import exporters
from labelward.importers import parse_csv
from labelward.pages.archives_print import median_archives_per_creator
from labelward.store_projects_archive_types import ArchiveRow
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def _archive(creator: str | None) -> ArchiveRow:
    return cast(ArchiveRow, {"created_by": creator})


class ArchivesMedianCreatorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.sara, _ = self.store.add_labeler("Sara5366")
        self.omar, _ = self.store.add_labeler("Omar5366")

    def tearDown(self) -> None:
        self.day.close()

    def test_median_hand_values(self) -> None:
        self.assertIsNone(median_archives_per_creator([]))
        self.assertIsNone(median_archives_per_creator([_archive(None), _archive("  ")]))
        entries = (
            [_archive("A")] * 7
            + [_archive("B")]
            + [_archive("C")] * 7
            + [_archive("D")] * 12
            + [_archive(None), _archive(""), _archive("  ")]
        )
        self.assertEqual(median_archives_per_creator(entries), Fraction(7))
        self.assertEqual(
            median_archives_per_creator(
                [_archive("A")] * 2 + [_archive("B")] * 9 + [_archive("C")] * 4
            ),
            Fraction(4),
        )
        self.assertEqual(
            median_archives_per_creator([_archive("A")] * 3 + [_archive("B")] * 4),
            Fraction(7, 2),
        )
        self.assertEqual(median_archives_per_creator([_archive("A")] * 5), Fraction(5))
        self.assertEqual(
            median_archives_per_creator(
                [_archive(" A "), _archive("A"), _archive("B")]
            ),
            Fraction(3, 2),
        )

    def _issue_year(self) -> None:
        self.store.set_fiscal_start_month(4, "Lead5366")
        months = [(2027, m) for m in range(4, 13)] + [(2028, m) for m in range(1, 4)]
        for year, month in months:
            result = parse_csv("id,text\n1,msg\n", LABELS)
            self.assertFalse(result["errors"])
            batch_id, _ = self.store.create_batch_from_import(
                f"Y5366 {year}-{month:02d}",
                "classification",
                LABELS,
                "csv",
                result,
                recorded_date=f"{year}-{month:02d}-10",
                project_answer="none",
                project_actor="Lead5366",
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
            exporters.make_delivery(self.store, batch_id, "csv", created_by="Lead5366")
            self.store.issue_period(
                "month",
                f"{year}-{month:02d}",
                issuer="Lead5366",
                issued_date=f"{year}-{month:02d}-28",
                no_note=True,
            )
        for period in ("2027-04", "2027-07", "2027-10", "2028-01"):
            self.store.issue_period(
                "quarter",
                period,
                issuer="Lead5366",
                issued_date="2028-04-05",
                no_note=True,
            )
        self.store.issue_period(
            "year",
            "2027-04",
            issuer="Lead5366",
            issued_date="2028-04-06",
            no_note=True,
        )

    def _archive(self, folder: str, creator: str, times: int) -> None:
        for _ in range(times):
            self.store.archive_year(
                "2027-04",
                folder,
                retention_until="2030-04-01",
                actor=creator,
                note="",
            )

    def test_median_screen_print_and_csv(self) -> None:
        day = self.day
        status, page = day.get("/periods")
        self.assertEqual(status, 200)
        self.assertIn("Median archives per creator: undefined", page)
        status, sheet = day.get("/periods/archives/print")
        self.assertEqual(status, 200)
        self.assertIn("Median archives per creator: undefined", sheet)
        status, raw = day.get("/periods/archives.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][-1], "median_archives_per_creator")

        self._issue_year()
        with tempfile.TemporaryDirectory(dir=".") as folder:
            self._archive(folder, "Alpha5366", 3)
            self._archive(folder, "Beta5366", 1)
            self._archive(folder, "Gamma5366", 2)
            status, page = day.get("/periods")
            self.assertEqual(status, 200)
            self.assertIn("Median archives per creator: 2.00", page)
            status, sheet = day.get("/periods/archives/print")
            self.assertEqual(status, 200)
            self.assertIn("Archives 6", sheet)
            self.assertIn("Median archives per creator: 2.00", sheet)
            status, raw = day.get("/periods/archives.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(rows[0][-1], "median_archives_per_creator")
            self.assertEqual(len(rows), 7)
            self.assertTrue(all(row[-1] == "2.00" for row in rows[1:]))

            self._archive(folder, "Delta5366", 4)
            status, page = day.get("/periods")
            self.assertEqual(status, 200)
            self.assertIn("Median archives per creator: 2.50", page)
            status, sheet = day.get("/periods/archives/print")
            self.assertEqual(status, 200)
            self.assertIn("Archives 10", sheet)
            self.assertIn("Median archives per creator: 2.50", sheet)
            status, raw = day.get("/periods/archives.csv")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            self.assertEqual(len(rows), 11)
            self.assertTrue(all(row[-1] == "2.50" for row in rows[1:]))


if __name__ == "__main__":
    unittest.main()
