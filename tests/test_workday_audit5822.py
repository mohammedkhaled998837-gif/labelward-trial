"""Workday audit: a cancelled entry must not stay silently payable.

Hand-calculated first (EGP, 2 places, half-up per line):
Dina 6.5 h x 47.35 = 307.775 -> 307.78;
Essam 4.25 h x 62.10 = 263.925 -> 263.93;
Farah 3 h x 55.555 = 166.665 -> 166.67.
Gamal 8 h x 40 = 320.00 is cancelled before the payout batch and
Hana has no entry; both are named as excluded and the statement
total is 307.78 + 263.93 + 166.67 = 738.38 over 13.75 hours.
The payout batch copies 738.38; paying Dina leaves paid 307.78
and remaining 430.60. Correcting Essam to 4.5 h x 62.10 = 279.45
and Farah to 3 h x 50 = 150.00 makes the statement
307.78 + 279.45 + 150.00 = 737.23, a difference of -1.15 against
the copied batch. Cancelling Farah's entry after that makes the
statement 307.78 + 279.45 = 587.23 (difference -151.15): her
copied 166.67 payout line is still pending, so the payout
screen, print, and CSV must name her entry cancelled with its
reason, and marking her paid must be refused naming the
166.67 EGP, until the entry is restored on the statement.
"""

import csv
import io
import unittest
from decimal import Decimal

from labelward.store_common import StoreError
from tests.http_helper import HttpDay


class WorkdayAudit5822Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        ids = {}
        for name in ("Dina", "Essam", "Farah", "Gamal", "Hana"):
            row, _ = self.store.add_labeler(name)
            ids[name] = row["id"]
        self.statement_id = self.store.create_wage_statement(
            "2026-12-21", "2026-12-27", "EGP", "2", created_by="Lead"
        )
        for name, hours, rate in (
            ("Dina", "6.5", "47.35"),
            ("Essam", "4.25", "62.10"),
            ("Farah", "3", "55.555"),
            ("Gamal", "8", "40"),
        ):
            self.store.add_wage_entry(
                self.statement_id, ids[name], hours, rate, recorded_by="Lead"
            )
        statement = self.store.get_wage_statement(self.statement_id)
        assert statement is not None
        self.entries = {e["labeler_name"]: e["id"] for e in statement["entries"]}
        self.store.cancel_wage_entry(
            self.statement_id,
            self.entries["Gamal"],
            reason="shift belonged to the next period",
            actor="Lead",
        )
        self.batch_id = self.store.create_payout_batch(
            self.statement_id, "PAY-5822", "bank", "Lead"
        )
        batch = self.store.get_payout_batch(self.batch_id)
        assert batch is not None
        self.lines = {line["labeler_name"]: line["id"] for line in batch["lines"]}

    def tearDown(self) -> None:
        self.day.close()

    def surfaces(self, kind: str) -> tuple[str, str, str]:
        base = (
            f"/wages/{self.statement_id}"
            if kind == "wages"
            else f"/payout/{self.batch_id}"
        )
        status, screen = self.day.get(base)
        self.assertEqual(status, 200)
        status, printed = self.day.get(f"{base}/print")
        self.assertEqual(status, 200)
        status, raw, _ = self.day.request("GET", f"{base}.csv")
        self.assertEqual(status, 200)
        return screen, printed, raw.decode("utf-8")

    def test_cancelled_entry_named_and_not_payable(self) -> None:
        store = self.store
        statement = store.get_wage_statement(self.statement_id)
        assert statement is not None
        self.assertEqual(
            (statement["total_pay"], statement["total_hours"]),
            ("738.38", "13.75"),
        )
        for surface in self.surfaces("wages"):
            for needle in (
                "307.78",
                "263.93",
                "166.67",
                "738.38",
                "Gamal",
                "shift belonged to the next period",
                "Hana",
            ):
                self.assertIn(needle, surface)
        rows = list(csv.reader(io.StringIO(self.surfaces("wages")[2])))
        line_sum = sum(
            Decimal(row[4])
            for row in rows
            if row and row[0] in ("Dina", "Essam", "Farah")
        )
        self.assertEqual(line_sum, Decimal("738.38"))

        store.mark_payout_paid(
            self.batch_id, self.lines["Dina"], "2026-12-28", "Lead", "TXN-D1"
        )
        batch = store.get_payout_batch(self.batch_id)
        assert batch is not None
        self.assertEqual(
            (batch["total"], batch["paid_total"], batch["remaining"]),
            ("738.38", "307.78", "430.60"),
        )
        for surface in self.surfaces("payout"):
            self.assertIn("738.38", surface)
            self.assertIn("430.60", surface)

        store.correct_wage_entry(
            self.statement_id,
            self.entries["Essam"],
            "4.5",
            "62.10",
            reason="late hours",
            actor="Lead",
        )
        store.correct_wage_entry(
            self.statement_id,
            self.entries["Farah"],
            "3",
            "50",
            reason="rate agreed lower",
            actor="Lead",
        )
        statement = store.get_wage_statement(self.statement_id)
        assert statement is not None
        self.assertEqual(statement["total_pay"], "737.23")
        for surface in self.surfaces("wages"):
            self.assertIn("279.45", surface)
            self.assertIn("150.00", surface)
            self.assertIn("737.23", surface)
        for surface in self.surfaces("payout"):
            self.assertIn("737.23", surface)
            self.assertIn("-1.15", surface)
            self.assertIn("430.60", surface)

        store.cancel_wage_entry(
            self.statement_id,
            self.entries["Farah"],
            reason="duplicate shift entry",
            actor="Lead",
        )
        statement = store.get_wage_statement(self.statement_id)
        assert statement is not None
        self.assertEqual(
            (statement["total_pay"], statement["total_hours"]),
            ("587.23", "11"),
        )
        for surface in self.surfaces("wages"):
            for needle in (
                "587.23",
                "Farah",
                "duplicate shift entry",
                "Gamal",
                "Hana",
            ):
                self.assertIn(needle, surface)
        for surface in self.surfaces("payout"):
            self.assertIn("587.23", surface)
            self.assertIn("-151.15", surface)
            self.assertIn("Farah", surface)
            self.assertIn("166.67", surface)
            self.assertIn("duplicate shift entry", surface)

        with self.assertRaises(StoreError) as caught:
            store.mark_payout_paid(
                self.batch_id, self.lines["Farah"], "2026-12-29", "Lead", "TXN-F1"
            )
        self.assertIn("Farah", str(caught.exception))
        self.assertIn("166.67 EGP", str(caught.exception))
        self.assertIn("duplicate shift entry", str(caught.exception))
        batch = store.get_payout_batch(self.batch_id)
        assert batch is not None
        self.assertEqual(
            (batch["paid_total"], batch["remaining"]), ("307.78", "430.60")
        )

        # Restoring the entry on the statement makes the copied
        # line payable again; the correction difference stands.
        store.restore_wage_entry(
            self.statement_id,
            self.entries["Farah"],
            reason="shift was real after all",
            actor="Lead",
        )
        store.mark_payout_paid(
            self.batch_id, self.lines["Farah"], "2026-12-29", "Lead", "TXN-F1"
        )
        batch = store.get_payout_batch(self.batch_id)
        assert batch is not None
        self.assertEqual(
            (batch["paid_total"], batch["remaining"]), ("474.45", "263.93")
        )
        for surface in self.surfaces("payout"):
            self.assertIn("737.23", surface)
            self.assertIn("-1.15", surface)

    def test_legacy_line_without_entry_link_still_refused(self) -> None:
        # A batch copied before lines carried their entry id: the
        # link is missing, but Farah's only statement entry is the
        # cancelled one, so paying her must still be refused.
        store = self.store
        store.db.execute(
            "UPDATE payout_lines SET entry_id = NULL WHERE id = ?",
            (self.lines["Farah"],),
        )
        store.db.commit()
        store.cancel_wage_entry(
            self.statement_id,
            self.entries["Farah"],
            reason="duplicate shift entry",
            actor="Lead",
        )
        with self.assertRaises(StoreError) as caught:
            store.mark_payout_paid(
                self.batch_id, self.lines["Farah"], "2026-12-29", "Lead", "TXN-F1"
            )
        self.assertIn("166.67 EGP", str(caught.exception))
        self.assertIn("duplicate shift entry", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
