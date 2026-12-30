"""Printable periods sheet and CSV.

Hand-calculated first: batch "=Apr <batch>" created 2027-04-10,
3 tasks double-labeled by Sara and Omar (positive/negative/neutral):
t-1 both positive -> agreed final positive.
t-2 both positive -> agreed final positive.
t-3 Sara positive, Omar negative -> adjudicated negative.
April 2027 now: imported 3, excluded 0, unlabeled 0,
final labels positive 2, negative 1.
Issue month 2027-04 as issuer "=Lead <x>" on 2027-05-01: v1 issued,
then equals now, so no delta rows. The sheet and CSV read the same
store.period_view + store.list_issued_periods as the screen, so the
numbers cannot disagree; markup is escaped on the sheet and formula
cells are escaped in the CSV. No level/period chosen is refused by
name (nothing assumed); an unknown level is refused by name; a
not-issued month is named as not issued.
"""

import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral"]


class PeriodsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.sara, _ = self.store.add_labeler("Sara")
        self.omar, _ = self.store.add_labeler("Omar")
        lines = ["id,text"] + [f"t-{i},message {i}" for i in range(1, 4)]
        result = parse_csv("\n".join(lines) + "\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "=Apr <batch>",
            "classification",
            LABELS,
            "csv",
            result,
            recorded_date="2027-04-10",
        )
        assert isinstance(batch_id, int)
        self.store.db.execute(
            "UPDATE batches SET created_at = ? WHERE id = ?",
            ("2027-04-10T09:00:00Z", batch_id),
        )
        self.store.db.commit()
        self.store.assign_batch(batch_id, [self.sara["id"], self.omar["id"]], 3)
        answers = {
            (self.sara["id"], "t-1"): "positive",
            (self.omar["id"], "t-1"): "positive",
            (self.sara["id"], "t-2"): "positive",
            (self.omar["id"], "t-2"): "positive",
            (self.sara["id"], "t-3"): "positive",
            (self.omar["id"], "t-3"): "negative",
        }
        for labeler in (self.sara, self.omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                self.store.submit(
                    assignment["id"],
                    [{"label": answers[(labeler["id"], assignment["external_id"])]}],
                )
        items = {i["external_id"]: i for i in self.store.list_items(batch_id)}
        self.store.adjudicate(
            items["t-3"]["id"], [{"label": "negative"}], "clear", "QA lead"
        )

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_sheet_same_numbers_as_screen(self) -> None:
        view = self.store.period_view("month", "2027-04")
        self.assertEqual(view["now"]["imported"], 3)
        self.assertEqual(view["now"]["excluded"], 0)
        self.assertEqual(view["now"]["unlabeled"], 0)
        self.assertEqual(
            view["now"]["per_label_final"], {"positive": 2, "negative": 1, "neutral": 0}
        )
        self.assertIsNone(view["issued"])

        status, sheet = self.day.get("/periods/print?level=month&period=2027-04")
        self.assertEqual(status, 200)
        self.assertIn("Printable periods", sheet)
        self.assertIn("month 2027-04", sheet)
        self.assertIn("not issued", sheet)
        self.assertIn("imported 3", sheet)
        self.assertIn("positive 2", sheet)
        self.assertIn("negative 1", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by / date", sheet)

        status, raw = self.day.get("/periods.csv?level=month&period=2027-04")
        self.assertEqual(status, 200)
        self.assertIn("level,period", raw)
        self.assertIn("month,2027-04", raw)
        self.assertIn("not issued", raw)

    def test_issued_sheet_names_version_issuer_and_hash(self) -> None:
        self.store.set_fiscal_start_month(4, actor="QA lead")
        self.store.issue_period(
            "month",
            "2027-04",
            issuer="=Lead <x>",
            issued_date="2027-05-01",
            note="close",
        )
        view = self.store.period_view("month", "2027-04")
        assert view["issued"] is not None
        self.assertEqual(view["issued"]["version_no"], 1)
        self.assertEqual(view["delta_lines"], [])

        status, sheet = self.day.get("/periods/print?level=month&period=2027-04")
        self.assertEqual(status, 200)
        self.assertIn("issued v1", sheet)
        self.assertIn("=Lead &lt;x&gt;", sheet)
        self.assertNotIn("=Lead <x>", sheet)
        self.assertIn(view["issued"]["md_sha256"], sheet)
        self.assertIn("No difference from the issued report.", sheet)

        status, raw = self.day.get("/periods.csv?level=month&period=2027-04")
        self.assertEqual(status, 200)
        self.assertIn("'=Lead <x>", raw)
        self.assertIn(view["issued"]["md_sha256"], raw)

    def test_no_choice_and_unknown_level_refused_by_name(self) -> None:
        status, body = self.day.get("/periods/print")
        self.assertEqual(status, 400)
        self.assertIn("no period is assumed", body)
        status, body = self.day.get("/periods.csv?level=month")
        self.assertEqual(status, 400)
        self.assertIn("no period is assumed", body)
        status, body = self.day.get("/periods/print?level=week&period=2027-04")
        self.assertEqual(status, 400)
        self.assertIn("unknown period level", body)

    def test_screen_links_to_sheet_and_csv(self) -> None:
        status, page = self.day.get("/periods?level=month&period=2027-04")
        self.assertEqual(status, 200)
        self.assertIn("/periods/print?level=month&amp;period=2027-04", page)
        self.assertIn("/periods.csv?level=month&amp;period=2027-04", page)
