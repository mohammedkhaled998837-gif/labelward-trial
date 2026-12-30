"""Annual report guards.

Quarter is exactly its issued months or refuses naming drift.
Concurrent issue has one winner, no raw sqlite errors.
Also: fiscal setting before month issue, issue-date rules,
frozen hash verified on serve.
"""

import os
import tempfile
import threading
import unittest

from labelward.store import Store, StoreError
from tests.test_annual_periods import make_batch


class AnnualB45Test(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.store.add_labeler("Sara")
        self.store.add_labeler("Omar")
        self.store.set_fiscal_start_month(4, actor="Lead")
        make_batch(
            self.store,
            "Apr",
            "2027-04-10",
            [("positive", "positive", None), ("positive", "positive", None)],
        )
        make_batch(self.store, "May", "2027-05-10", [("negative", "negative", None)])
        make_batch(self.store, "Jun", "2027-06-10", [("neutral", "neutral", None)])
        for month in ("2027-04", "2027-05", "2027-06"):
            self.store.issue_period(
                "month", month, issuer="Lead", issued_date="2027-07-01", note="close"
            )

    def tearDown(self) -> None:
        self.store.close()

    def test_b4_late_batch_quarter_refuses_naming_drift(self) -> None:
        make_batch(
            self.store,
            "AprLate",
            "2027-04-20",
            [("positive", "negative", "negative")] * 4,
        )
        with self.assertRaises(StoreError) as ctx:
            self.store.issue_period(
                "quarter",
                "2027-04",
                issuer="Lead",
                issued_date="2027-07-02",
                note="Q1 close",
            )
        message = str(ctx.exception)
        self.assertIn("imported", message)
        self.assertIn("4", message)
        self.assertIn("8", message)
        self.assertEqual(
            [r for r in self.store.list_issued_periods() if r["level"] == "quarter"], []
        )

    def test_b5_concurrent_reissue_one_winner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "race.db")
            seed = Store(path)
            seed.set_fiscal_start_month(4, actor="Lead")
            seed.issue_period(
                "month",
                "2027-04",
                issuer="Lead",
                issued_date="2027-05-01",
                note="close",
            )
            seed.close()
            results: list[str] = []

            def worker() -> None:
                store = Store(path)
                try:
                    store.issue_period(
                        "month",
                        "2027-04",
                        issuer="Lead",
                        issued_date="2027-05-02",
                        note="again",
                        reason="Late batch found",
                    )
                    results.append("ok")
                except StoreError:
                    results.append("refused")
                except Exception as exc:  # raw sqlite error leak
                    results.append(f"raw:{type(exc).__name__}")
                finally:
                    store.close()

            threads = [threading.Thread(target=worker) for _ in range(4)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
            self.assertEqual(sorted(results), ["ok", "refused", "refused", "refused"])
            check = Store(path)
            issued = [r for r in check.list_issued_periods() if r["status"] == "issued"]
            self.assertEqual([r["version_no"] for r in issued], [1, 2])
            check.close()

    def test_month_issue_requires_fiscal_setting(self) -> None:
        store = Store(":memory:")
        with self.assertRaises(StoreError) as ctx:
            store.issue_period(
                "month",
                "2027-04",
                issuer="Lead",
                issued_date="2027-05-01",
                note="close",
            )
        self.assertIn("fiscal", str(ctx.exception).lower())
        self.assertEqual(store.list_issued_periods(), [])
        store.close()

    def test_issue_date_rules(self) -> None:
        with self.assertRaises(StoreError):
            self.store.issue_period(
                "month",
                "2030-01",
                issuer="Lead",
                issued_date="2020-01-01",
                note="close",
            )
        before = self.store.list_issued_periods()
        with self.assertRaises(StoreError) as ctx:
            self.store.issue_period(
                "month",
                "2027-07",
                issuer="Lead",
                issued_date="2999-01-01",
                note="close",
            )
        self.assertIn("2999-01-01", str(ctx.exception))
        self.assertEqual(self.store.list_issued_periods(), before)

    def test_hash_tamper_refused_on_serve(self) -> None:
        row = self.store.list_issued_periods()[0]
        self.store.db.execute(
            "UPDATE issued_period_reports SET report_md = ? WHERE id = ?",
            (b"forged", row["id"]),
        )
        self.store.db.commit()
        with self.assertRaises(StoreError) as ctx:
            self.store.get_issued_period(row["id"])
        self.assertIn("hash", str(ctx.exception).lower())
        listed = {r["id"]: r for r in self.store.list_issued_periods()}
        self.assertFalse(listed[row["id"]]["hash_ok"])


if __name__ == "__main__":
    unittest.main()
