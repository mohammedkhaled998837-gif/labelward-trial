"""money-seven on Labelward, hand-calculated first.

Statement 15+40+25+20=100.00 EGP. A15 paid, paid again refused,
returned 2026-02-03; its reference REF15 must not settle B40.
B40+C25 paid = 65.00, remaining 35.00. C25 returned 2026-02-10
leaves paid 40.00, remaining 60.00, and the original paid date
2026-01-31, reference REF25, return date, and return reason stay
visible on screen, print, and CSV. Repaying C25 with REF25 again
is refused; with REF25B paid is 65.00, remaining 35.00, and the
return record still shows. An old database without the return
columns opens losing nothing. A batch recorded 2026-02-01 counts in February, not
January. Future paid date and paid date before period end refused.
Alpha project report carries no BetaSecret. Backup restored to a
separate copy keeps 100.00/40.00/60.00; same import file again on
the Cairo clock-change date 2026-10-29 is refused.
"""

import datetime
import hashlib
import os
import re
import sqlite3
import tempfile
import unittest
from unittest import mock

from labelward import store_common
from labelward.importers import parse_csv
from labelward.store import Store
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class MoneySevenLabelwardTest(unittest.TestCase):
    def setUp(self) -> None:
        # Money-seven runs on the real day, not the suite's pinned
        # day, so tomorrow is refused for real.
        real_today = mock.patch.object(store_common, "today", datetime.date.today)
        real_today.start()
        self.addCleanup(real_today.stop)
        self.day = HttpDay()
        self.store = self.day.store
        self.ids = {}
        for name in ("A15", "B40", "C25", "D20"):
            row, _ = self.store.add_labeler(name)
            self.ids[name] = row["id"]
        self.alpha = self.store.create_project("AlphaClient", "QA")["id"]
        self.beta = self.store.create_project("BetaSecret", "QA")["id"]
        self.alpha_csv = b"id,text\n1,alpha one\n2,alpha two\n"
        self._import("AlphaFeb", self.alpha_csv, self.alpha, "2026-02-01")
        self._import("BetaFeb", b"id,text\n1,beta one\n", self.beta, "2026-02-01")
        _, _, loc = self.day.post_form(
            "/wages",
            {
                "period_start": "2026-01-01",
                "period_end": "2026-01-31",
                "currency": "EGP",
                "decimal_places": "2",
                "created_by": "QA",
            },
        )
        assert loc
        wages_match = re.search(r"/wages/(\d+)", loc)
        assert wages_match is not None
        self.sid = int(wages_match.group(1))
        for name, amount in (("A15", 15), ("B40", 40), ("C25", 25), ("D20", 20)):
            self.day.post_form(
                f"/wages/{self.sid}/entries",
                {
                    "labeler_id": str(self.ids[name]),
                    "hours": "1",
                    "hourly_rate": str(amount),
                    "recorded_by": "QA",
                },
            )
        _, _, loc = self.day.post_form(
            f"/wages/{self.sid}/payout",
            {"reference": "PAY-M7", "method": "bank", "created_by": "QA"},
        )
        assert loc
        payout_match = re.search(r"/payout/(\d+)", loc)
        assert payout_match is not None
        self.pid = int(payout_match.group(1))
        batch = self.store.get_payout_batch(self.pid)
        assert batch
        self.lines = {line["labeler_name"]: line["id"] for line in batch["lines"]}

    def tearDown(self) -> None:
        self.day.close()

    def _import(self, name: str, raw: bytes, project: object, date: str) -> object:
        return self.store.create_batch_from_import(
            name,
            "classification",
            LABELS,
            "csv",
            parse_csv(raw.decode(), LABELS),
            content_hash=hashlib.sha256(raw).hexdigest(),
            recorded_date=date,
            project_answer=f"existing:{project}",
            project_actor="QA",
        )

    def pay(self, name: str, on: str, ref: str) -> str:
        _, _, loc = self.day.post_form(
            f"/payout/{self.pid}/lines/{self.lines[name]}/paid",
            {"paid_on": on, "paid_by": "QA", "payment_reference": ref},
        )
        return loc or ""

    def pending(self, name: str, returned_on: str) -> str:
        _, _, loc = self.day.post_form(
            f"/payout/{self.pid}/lines/{self.lines[name]}/pending",
            {
                "reason": "bank returned it: account closed",
                "actor": "QA",
                "returned_on": returned_on,
            },
        )
        return loc or ""

    def totals(self) -> tuple[str, str, str]:
        batch = self.store.get_payout_batch(self.pid)
        assert batch
        return batch["total"], batch["paid_total"], batch["remaining"]

    def test_money_seven(self) -> None:
        # 2: February batch is not in January.
        _, jan = self.day.get("/month?start=2026-01-01&end=2026-01-31")
        _, feb = self.day.get("/month?start=2026-02-01&end=2026-02-28")
        self.assertNotIn("AlphaFeb", jan)
        self.assertIn("AlphaFeb", feb)
        # 1: pay 15, again refused, returned reference settles nothing.
        self.assertIn("msg=", self.pay("A15", "2026-02-01", "REF15"))
        self.assertEqual(self.totals(), ("100.00", "15.00", "85.00"))
        self.assertIn("already%20marked%20paid", self.pay("A15", "2026-02-01", "X"))
        self.assertIn("msg=", self.pending("A15", "2026-02-03"))
        self.assertEqual(self.totals(), ("100.00", "0.00", "100.00"))
        self.assertIn("REF15", self.pay("B40", "2026-02-03", "REF15"))
        self.assertEqual(self.totals(), ("100.00", "0.00", "100.00"))
        # 3: future and before-period-end paid dates refused.
        self.assertIn("future", self.pay("D20", "2999-01-01", "REF-F"))
        self.assertIn("before", self.pay("D20", "2026-01-15", "REF-E"))
        # 4: partial 40+25=65, remaining 35.
        self.assertIn("msg=", self.pay("B40", "2026-02-03", "REF40"))
        self.assertIn("msg=", self.pay("C25", "2026-01-31", "REF25"))
        self.assertEqual(self.totals(), ("100.00", "65.00", "35.00"))
        # 5: reversal in February stays dated and referenced.
        self.assertIn("msg=", self.pending("C25", "2026-02-10"))
        self.assertEqual(self.totals(), ("100.00", "40.00", "60.00"))
        _, page = self.day.get(f"/payout/{self.pid}")
        self.assertIn("2026-02-10", page)
        self.assertIn("REF25", page)
        self.assertIn("2026-01-31", page)
        self.assertIn("account closed", page)
        _, printed = self.day.get(f"/payout/{self.pid}/print")
        self.assertIn("2026-02-10", printed)
        self.assertIn("account closed", printed)
        _, raw, _ = self.day.request("GET", f"/payout/{self.pid}.csv")
        self.assertIn("2026-02-10", raw.decode())
        self.assertIn("REF25", raw.decode())
        self.assertIn("2026-01-31", raw.decode())
        self.assertIn("account closed", raw.decode())
        # Same returned reference cannot repay even its own line.
        self.assertIn("REF25", self.pay("C25", "2026-02-11", "REF25"))
        self.assertEqual(self.totals(), ("100.00", "40.00", "60.00"))
        self.assertIn("msg=", self.pay("C25", "2026-02-11", "REF25B"))
        self.assertEqual(self.totals(), ("100.00", "65.00", "35.00"))
        _, page = self.day.get(f"/payout/{self.pid}")
        self.assertIn("returned 2026-02-10", page)
        self.assertIn("account closed", page)
        # 6: one project report, no other project.
        alpha_batch = next(
            b["id"] for b in self.store.list_batches() if b["name"] == "AlphaFeb"
        )
        for path in (
            f"/batch/{alpha_batch}/project/print",
            f"/batch/{alpha_batch}/project.csv",
        ):
            _, raw, _ = self.day.request("GET", path)
            self.assertNotIn("BetaSecret", raw.decode())
            self.assertNotIn("BetaFeb", raw.decode())
        # 7: backup to separate copy, same numbers; duplicate import.
        # C25 was repaid above: paid 40+25=65, remaining 35.
        with tempfile.TemporaryDirectory(
            dir=os.environ.get("TMPDIR") or None
        ) as folder:
            self.day.post_form("/backup", {"folder": folder, "created_by": "QA"})
            backup = next(
                os.path.join(folder, name)
                for name in os.listdir(folder)
                if name.endswith(".sqlite3")
            )
            target = os.path.join(folder, "restored.sqlite3")
            self.day.post_form(
                "/backup/restore",
                {"backup_path": backup, "target_path": target, "actor": "QA"},
            )
            restored = Store(target)
            try:
                batch = restored.get_payout_batch(self.pid)
                assert batch
                self.assertEqual(
                    (batch["total"], batch["paid_total"], batch["remaining"]),
                    ("100.00", "65.00", "35.00"),
                )
            finally:
                restored.close()
        with self.assertRaises(Exception) as caught:
            self._import("AlphaAgain", self.alpha_csv, self.alpha, "2026-10-29")
        self.assertIn("already imported", str(caught.exception))

    def test_old_database_opens_losing_nothing(self) -> None:
        with tempfile.TemporaryDirectory(
            dir=os.environ.get("TMPDIR") or None
        ) as folder:
            path = os.path.join(folder, "old.sqlite3")
            old = sqlite3.connect(path)
            old.execute(
                "CREATE TABLE payout_lines (id INTEGER PRIMARY KEY, "
                "batch_id INTEGER NOT NULL, entry_id INTEGER, "
                "labeler_name TEXT NOT NULL, amount TEXT NOT NULL, "
                "status TEXT NOT NULL, paid_on TEXT, paid_by TEXT, "
                "payment_reference TEXT, pending_reason TEXT)"
            )
            old.execute(
                "INSERT INTO payout_lines VALUES "
                "(1, 1, NULL, 'Mona', '25.00', 'paid', '2026-01-31', "
                "'QA', 'REF-OLD', NULL)"
            )
            old.commit()
            old.close()
            store = Store(path)
            try:
                row = store.db.execute(
                    "SELECT labeler_name, amount, paid_on, "
                    "payment_reference, returned_on, return_reason "
                    "FROM payout_lines WHERE id = 1"
                ).fetchone()
                self.assertEqual(
                    tuple(row),
                    ("Mona", "25.00", "2026-01-31", "REF-OLD", None, None),
                )
            finally:
                store.close()


if __name__ == "__main__":
    unittest.main()
