"""Cases 13 and 14 (sheet 6141), hand-calculated before running.

Case 13: May statement Sara 20 h x 50 = 1000.00, Omar 10 h x 40 =
400.00, total 1400.00, payout PAY-1 paid in full. Correcting Sara
20 -> 21 h at the work-day price 50 makes her owed 1050.00 and the
statement 1450.00; PAY-1 stays 1400.00/1400.00/0.00 and supplement
PAY-2 pays Sara 50.00, Omar 0.00. Correcting again 21 -> 22 h:
owed 1100.00, statement 1500.00, PAY-3 adds only the new 50.00.
Correcting Omar down 10 -> 9 h x 40 = 360.00: statement 1460.00
against copied batches 1500.00, so 40.00 overpaid and a new payout
refuses naming the 40.00.

Case 14: sound month, Alpha finals positive 2 / negative 2,
agreement 4/4 = 100.00%, Beta same distribution (drift 0), gold
covered 2/2, checklist done, no duplicates, no open handover.
Wages two prices Sara 1000.00 + Omar 400.00 = 1400.00; Sara paid
in full, Omar pending: paid 1000.00, remaining 400.00 (partial,
correct). Every check report is silent, then each catches a real
wrong case made afterwards.
"""

import re
import unittest

from labelward.importers import parse_csv
from labelward.store_common import StoreError
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class Cases1314Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.sara, _ = self.store.add_labeler("Sara")
        self.omar, _ = self.store.add_labeler("Omar")

    def tearDown(self) -> None:
        self.day.close()

    def _batch(
        self, name: str, texts: list[str], answers: dict[str, tuple[str, str]]
    ) -> int:
        csv_text = (
            "id,text\n"
            + "\n".join(f"t-{i + 1},{t}" for i, t in enumerate(texts))
            + "\n"
        )
        result = parse_csv(csv_text, LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.store.assign_batch(
            batch_id, [self.sara["id"], self.omar["id"]], len(texts)
        )
        items = {r["external_id"]: r["id"] for r in self.store.list_items(batch_id)}
        for external, pair in answers.items():
            for labeler_id, label in zip(
                (self.sara["id"], self.omar["id"]), pair, strict=True
            ):
                row = self.store.db.execute(
                    "SELECT id FROM assignments WHERE item_id=? AND labeler_id=?",
                    (items[external], labeler_id),
                ).fetchone()
                self.store.submit(int(row["id"]), [{"label": label}])
        return batch_id

    def _statement(self) -> int:
        statement_id = self.store.create_wage_statement(
            "2026-05-01", "2026-05-31", "EGP", "2", created_by="QA lead"
        )
        self.store.add_wage_entry(
            statement_id, self.sara["id"], "20", "50", recorded_by="QA lead"
        )
        self.store.add_wage_entry(
            statement_id, self.omar["id"], "10", "40", recorded_by="QA lead"
        )
        return int(statement_id)

    def _pay(self, batch_id: int, name: str, date: str, reference: str) -> None:
        batch = self.store.get_payout_batch(batch_id)
        assert batch is not None
        line = next(x for x in batch["lines"] if x["labeler_name"] == name)
        self.store.mark_payout_paid(batch_id, line["id"], date, "QA lead", reference)

    def _amounts(self, batch_id: int) -> dict[str, str]:
        batch = self.store.get_payout_batch(batch_id)
        assert batch is not None
        return {x["labeler_name"]: x["amount"] for x in batch["lines"]}

    def test_case13_correction_after_paid(self) -> None:
        store = self.store
        statement_id = self._statement()
        pay1 = store.create_payout_batch(statement_id, "PAY-1", "bank", "QA lead")
        self._pay(pay1, "Sara", "2026-05-31", "TXN-1")
        self._pay(pay1, "Omar", "2026-06-01", "TXN-2")
        statement = store.get_wage_statement(statement_id)
        assert statement is not None
        entries = {e["labeler_name"]: e["id"] for e in statement["entries"]}

        store.correct_wage_entry(
            statement_id,
            entries["Sara"],
            "21",
            "50",
            reason="late timesheet",
            actor="QA lead",
        )
        statement = store.get_wage_statement(statement_id)
        batch1 = store.get_payout_batch(pay1)
        assert statement is not None and batch1 is not None
        self.assertEqual(statement["total_pay"], "1450.00")
        self.assertEqual(
            (batch1["total"], batch1["paid_total"], batch1["remaining"]),
            ("1400.00", "1400.00", "0.00"),
        )
        pay2 = store.create_payout_batch(statement_id, "PAY-2", "bank", "QA lead")
        self.assertEqual(self._amounts(pay2), {"Sara": "50.00", "Omar": "0.00"})
        self._pay(pay2, "Sara", "2026-06-02", "TXN-3")

        store.correct_wage_entry(
            statement_id,
            entries["Sara"],
            "22",
            "50",
            reason="second late timesheet",
            actor="QA lead",
        )
        statement = store.get_wage_statement(statement_id)
        assert statement is not None
        self.assertEqual(statement["total_pay"], "1500.00")
        pay3 = store.create_payout_batch(statement_id, "PAY-3", "bank", "QA lead")
        self.assertEqual(self._amounts(pay3), {"Sara": "50.00", "Omar": "0.00"})
        self._pay(pay3, "Sara", "2026-06-03", "TXN-4")
        batch1 = store.get_payout_batch(pay1)
        batch2 = store.get_payout_batch(pay2)
        assert batch1 is not None and batch2 is not None
        self.assertEqual(batch1["total"], "1400.00")
        self.assertEqual(batch2["total"], "50.00")

        store.correct_wage_entry(
            statement_id,
            entries["Omar"],
            "9",
            "40",
            reason="hours were overstated",
            actor="QA lead",
        )
        statement = store.get_wage_statement(statement_id)
        assert statement is not None
        self.assertEqual(statement["total_pay"], "1460.00")
        with self.assertRaises(StoreError) as caught:
            store.create_payout_batch(statement_id, "PAY-4", "bank", "QA lead")
        self.assertIn("40.00", str(caught.exception))
        self.assertIn("overpaid", str(caught.exception))
        batches = store.db.execute(
            "SELECT COUNT(*) AS n FROM payout_batches WHERE statement_id = ?",
            (statement_id,),
        ).fetchone()
        self.assertEqual(batches["n"], 3)

        status, page = self.day.get(f"/wages/{statement_id}")
        page = re.sub(r"\s+", " ", page)
        self.assertEqual(status, 200)
        self.assertIn("1460.00", page)
        self.assertIn("late timesheet", page)

    def test_case14_sound_month_check_reports(self) -> None:
        store = self.store
        day = self.day
        raw_get = day.get

        def get(path: str) -> tuple[int, str]:
            status, page = raw_get(path)
            return status, re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", page))

        day_get = get
        agree = {
            "t-1": ("positive", "positive"),
            "t-2": ("positive", "positive"),
            "t-3": ("negative", "negative"),
            "t-4": ("negative", "negative"),
        }
        alpha = self._batch("Alpha", ["one", "two", "three", "four"], agree)
        beta = self._batch("Beta", ["five", "six", "seven", "eight"], agree)
        store.import_gold_csv(
            alpha,
            b"external_id,text,expected_label\n"
            b"G1,gold one,positive\nG2,gold two,negative\n",
            "QA lead",
        )
        store.add_delivery_checklist_item(
            alpha,
            "Sign-off",
            "Sara",
            "2026-05-31",
            "done",
            "QA lead",
            done_date="2026-05-30",
            done_by="Sara",
        )
        store.add_quality_gate(alpha, "agreement", "50", "QA lead")
        store.set_quality_bar(alpha, "50", "QA lead")
        statement_id = self._statement()
        pay1 = store.create_payout_batch(statement_id, "PAY-1", "bank", "QA lead")
        self._pay(pay1, "Sara", "2026-05-31", "TXN-1")

        # Silent on the sound month.
        status, page = day_get(f"/batch/{alpha}/drift?other={beta}")
        self.assertEqual(status, 200)
        self.assertRegex(page, r"Total variation distance:\s+0\.0000")
        status, page = day_get(f"/batch/{alpha}/duplicates?similarity=0.9")
        self.assertIn("0 pair(s)", page)
        self.assertIn("No pairs at or above your threshold.", page)
        status, page = day_get(f"/batch/{alpha}/delivery-checklist")
        self.assertIn("Sign-off", page)
        self.assertNotIn("overdue", page.lower())
        status, page = day_get(f"/batch/{alpha}/gold-coverage")
        self.assertIn("Labels covered 2 of 2 (100.0%)", page)
        self.assertIn("Uncovered labels none", page)
        status, page = day_get(f"/batch/{alpha}/quality")
        self.assertEqual(status, 200)
        self.assertIn("no errors against final labels", page)
        status, page = day_get(f"/batch/{alpha}/disagreements")
        self.assertIn("Double-labeled tasks finished by both: 4", page)
        self.assertIn("4/4", page)
        status, page = day_get(f"/batch/{alpha}/quality-gate")
        self.assertIn("pass 1, fail 0", page)
        status, page = day_get(f"/batch/{alpha}/quality-bar/print")
        self.assertEqual(status, 200)
        status, page = day_get("/")
        self.assertNotIn("Overdue, still missing", page)
        status, page = day_get(f"/wages/{statement_id}")
        self.assertNotIn("no entry in this statement", page)
        self.assertIn("correction difference since copy 0.00", page)
        self.assertIn("paid 1000.00 of 1400.00 EGP, remaining 400.00", page)
        status, page = day_get("/handover/open-items/print")
        self.assertIn("Open items 0.", page)
        status, page = day_get(f"/payout/{pay1}")
        self.assertIn("difference (statement now - batch total) 0.00", page)

        # Each catches a real wrong case.
        gamma = self._batch(
            "Gamma",
            ["nine", "ten", "eleven", "twelve"],
            {f"t-{i}": ("positive", "positive") for i in range(1, 5)},
        )
        status, page = day_get(f"/batch/{alpha}/drift?other={gamma}")
        self.assertRegex(page, r"Total variation distance:\s+50\.0000")
        delta = self._batch(
            "Delta",
            ["same text here", "same text here"],
            {"t-1": ("positive", "positive"), "t-2": ("negative", "negative")},
        )
        status, page = day_get(f"/batch/{delta}/duplicates?similarity=0.9")
        self.assertIn("1 pair(s)", page)
        store.add_delivery_checklist_item(
            alpha, "Late item", "Sara", "2026-01-01", "missing", "QA lead"
        )
        status, page = day_get("/")
        self.assertIn("Overdue, still missing", page)
        self.assertIn("Late item", page)
        store.add_labeler("Mona")
        status, page = day_get(f"/wages/{statement_id}")
        self.assertIn("Mona has no entry in this statement", page)
        handover_id = store.create_handover(
            "night",
            from_name="Sara",
            to_name="Omar",
            note="check",
            created_by="Sara",
        )
        store.add_handover_item(
            handover_id, "Recheck t-1", owner="Omar", created_by="Sara"
        )
        status, page = day_get("/handover/open-items/print")
        self.assertIn("Open items 1.", page)
        self.assertIn("Recheck t-1", page)
        status, page = day_get(f"/batch/{alpha}/delivery-checklist")
        self.assertIn("Late item", page)
        self.assertIn("missing", page)
        epsilon = self._batch(
            "Epsilon",
            ["thirteen", "fourteen"],
            {"t-1": ("positive", "positive"), "t-2": ("negative", "negative")},
        )
        store.import_gold_csv(
            epsilon,
            b"external_id,text,expected_label\nG1,gold one,positive\n",
            "QA lead",
        )
        status, page = day_get(f"/batch/{epsilon}/gold-coverage")
        self.assertIn("Labels covered 1 of 2 (50.0%)", page)
        self.assertIn("Uncovered labels negative", page)
        zeta = self._batch("Zeta", ["fifteen"], {"t-1": ("positive", "negative")})
        status, page = day_get(f"/batch/{zeta}/disagreements")
        self.assertIn("Double-labeled tasks finished by both: 1", page)
        self.assertIn("0/1", page)
        zeta_item = store.list_items(zeta)[0]["id"]
        store.adjudicate(zeta_item, [{"label": "positive"}], "lead call", "QA lead")
        status, page = day_get(f"/batch/{zeta}/quality")
        self.assertIn("chose negative x1 when final was positive", page)
        store.add_quality_gate(zeta, "agreement", "50", "QA lead")
        status, page = day_get(f"/batch/{zeta}/quality-gate")
        self.assertIn("pass 0, fail 1", page)


if __name__ == "__main__":
    unittest.main()
