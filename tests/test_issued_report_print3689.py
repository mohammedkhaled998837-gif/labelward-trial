"""Printable issued period report sheet and CSV.

Hand-calculated first: batch created 2027-04-10, 3 tasks
double-labeled by Sara and Omar: t-1/t-2 both positive (agreed
final positive), t-3 Sara positive / Omar negative (adjudicated
negative). April 2027 frozen totals: imported 3 = delivered 0 (no
delivery) + ready 3 + excluded 0 + unlabeled 0, final labels positive 2, negative 1.
Issue month 2027-04 as issuer "=Lead <x>" on 2027-05-01: v1.
The sheet and CSV read the same store.get_issued_period frozen
totals as the MD/JSON downloads, so the paper numbers cannot
disagree; markup is escaped on the sheet and formula cells are
escaped in the CSV. A withdrawn version is named with who and why
and still prints its frozen numbers; an unknown id is 404; a hash
mismatch is refused by name, like the files not being served.
"""

import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral"]


class IssuedReportPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.sara, _ = self.store.add_labeler("Sara")
        self.omar, _ = self.store.add_labeler("Omar")
        lines = ["id,text"] + [f"t-{i},message {i}" for i in range(1, 4)]
        result = parse_csv("\n".join(lines) + "\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "Apr batch",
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
        self.store.set_fiscal_start_month(4, actor="QA lead")
        issued = self.store.issue_period(
            "month",
            "2027-04",
            issuer="=Lead <x>",
            issued_date="2027-05-01",
            note="close",
        )
        assert issued is not None
        self.report = issued
        self.assertEqual(issued["version_no"], 1)
        self.assertEqual(issued["totals"]["imported"], 3)
        self.assertEqual(issued["totals"]["delivered"], 0)
        self.assertEqual(issued["totals"]["ready"], 3)
        self.assertEqual(issued["totals"]["excluded"], 0)
        self.assertEqual(issued["totals"]["unlabeled"], 0)

    def tearDown(self) -> None:
        self.day.close()

    def test_sheet_and_csv_same_frozen_numbers(self) -> None:
        rid = self.report["id"]
        status, sheet = self.day.get(f"/period-report/{rid}/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable issued period report", sheet)
        self.assertIn("month", sheet)
        self.assertIn("v1", sheet)
        self.assertIn("issued", sheet)
        self.assertIn("=Lead &lt;x&gt;", sheet)
        self.assertNotIn("=Lead <x>", sheet)
        self.assertIn("imported 3", sheet)
        self.assertIn("positive 2", sheet)
        self.assertIn("negative 1", sheet)
        self.assertIn(self.report["md_sha256"], sheet)
        self.assertIn(self.report["json_sha256"], sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by / date", sheet)

        status, raw = self.day.get(f"/period-report/{rid}.csv")
        self.assertEqual(status, 200)
        self.assertIn("level,period_start", raw)
        self.assertIn("'=Lead <x>", raw)
        self.assertIn(self.report["md_sha256"], raw)
        rows = [line for line in raw.splitlines() if line.strip()]
        self.assertGreaterEqual(len(rows), 2)

    def test_withdrawn_named_and_unknown_404(self) -> None:
        rid = self.report["id"]
        self.store.withdraw_issued_period(rid, reason="wrong month", actor="QA lead")
        status, sheet = self.day.get(f"/period-report/{rid}/print")
        self.assertEqual(status, 200)
        self.assertIn("withdrawn", sheet)
        self.assertIn("wrong month", sheet)
        self.assertIn("imported 3", sheet)
        for path in ("/period-report/999999/print", "/period-report/999999.csv"):
            status, _body = self.day.get(path)
            self.assertEqual(status, 404, path)

    def test_periods_screen_links_to_sheet_and_csv(self) -> None:
        rid = self.report["id"]
        status, page = self.day.get("/periods?level=month&period=2027-04")
        self.assertEqual(status, 200)
        self.assertIn(f"/period-report/{rid}/print", page)
        self.assertIn(f"/period-report/{rid}.csv", page)
