"""Cases 8 and 10 hand numbers.

8: March Sara 50x20=1000.00, Omar 25x20=500.00, total 1500.00
copied into payout. Later Sara 40x20=800.00 (-200) and Omar
cancelled (-500): copied 1500.00, difference -700.00, now 800.00
on statement screen, print, and CSV alike.
10: checklist item due 2026-03-01 missing stays overdue on home
until done is recorded.
"""

import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay


class Cases810Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def test_march_copied_total_survives_april_correction(self) -> None:
        sara, _ = self.store.add_labeler("Sara", "2026-01-05")
        omar, _ = self.store.add_labeler("Omar", "2026-01-05")
        sid = self.store.create_wage_statement(
            "2026-03-01", "2026-03-31", "EGP", "2", created_by="lead"
        )
        e1 = self.store.add_wage_entry(sid, sara["id"], "50", "20", recorded_by="lead")
        e2 = self.store.add_wage_entry(sid, omar["id"], "25", "20", recorded_by="lead")
        self.store.create_payout_batch(sid, "MAR", "bank", "lead")
        self.store.correct_wage_entry(
            sid, e1, "40", "20", reason="recount", actor="lead"
        )
        self.store.cancel_wage_entry(sid, e2, reason="not worked", actor="lead")
        statement = self.store.get_wage_statement(sid)
        assert statement is not None
        self.assertEqual(statement["copied_total"], "1500.00")
        self.assertEqual(statement["correction_difference"], "-700.00")
        self.assertEqual(statement["total_pay"], "800.00")
        for path in (f"/wages/{sid}", f"/wages/{sid}/print", f"/wages/{sid}.csv"):
            code, page = self.day.get(path)
            self.assertEqual(code, 200, path)
            self.assertIn("1500.00", page, path)
            self.assertIn("-700.00", page, path)
            self.assertIn("800.00", page, path)

    def test_overdue_missing_stays_on_home_until_done(self) -> None:
        result = parse_csv("id,text\nt-1,task\n", ["positive", "negative"])
        bid, _ = self.store.create_batch_from_import(
            "March batch", "classification", ["positive", "negative"], "csv", result
        )
        item_id = self.store.add_delivery_checklist_item(
            bid, "Client sign-off", "Sara", "2026-03-01", "missing", "lead"
        )
        code, home = self.day.get("/")
        self.assertEqual(code, 200)
        self.assertIn("Client sign-off", home)
        self.assertIn("overdue", home.lower())
        self.assertIn("2026-03-01", home)
        self.store.correct_delivery_checklist_item(
            bid,
            item_id,
            "Client sign-off",
            "Sara",
            "2026-03-01",
            "done",
            "signed",
            "lead",
            done_date="2026-04-15",
            done_by="Sara",
        )
        code, home = self.day.get("/")
        self.assertNotIn("Client sign-off", home)


if __name__ == "__main__":
    unittest.main()
