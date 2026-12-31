"""0.2.0 small items: recorded left date shown; early issue warned.

Hand first: Sara joined 2026-05-01 and is recorded as left on
2026-05-15 (reason "moved", recorded by Lead) on a later writing
day. The /labelers screen, printable roster and roster CSV must
read "left 2026-05-15: moved (recorded by Lead)" — the recorded
left_date, never the left_at writing timestamp. Omar's old record
has no left_date at all: it reads "left date not recorded", never
the writing day dressed up as the leaving day.

Issuing May 2026 on 2026-05-20, before the month ends
(2026-05-31), carries a warning on the report face like the
more-than-366-days-late warning, recorded as entered. Issuing
April 2026 on 2026-05-01, after it ended, carries no warning.
"""

import csv
import io
import json
import unittest

from tests.http_helper import HttpDay


class Small6114Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()

    def tearDown(self) -> None:
        self.day.close()

    def test_recorded_left_date_shown_not_writing_day(self) -> None:
        day = self.day
        for name in ("Sara6114", "Omar6114"):
            status, _, _ = day.post_form(
                "/labelers", {"name": name, "joined_date": "2026-05-01"}
            )
            self.assertIn(status, (200, 303))
        ids = {r["name"]: r["id"] for r in day.store.list_labelers()}
        status, _, _ = day.post_form(
            f"/labelers/{ids['Sara6114']}/left",
            {
                "reason": "moved",
                "recorded_by": "Lead",
                "left_date": "2026-05-15",
            },
        )
        self.assertIn(status, (200, 303))
        status, _, _ = day.post_form(
            f"/labelers/{ids['Omar6114']}/left",
            {
                "reason": "moved",
                "recorded_by": "Lead",
                "left_date": "2026-05-16",
            },
        )
        self.assertIn(status, (200, 303))
        # Omar's record predates left_date: only the writing
        # timestamp stands, and it must not pose as the left date.
        day.store.db.execute(
            "UPDATE labelers SET left_date = NULL WHERE id = ?",
            (ids["Omar6114"],),
        )
        day.store.db.commit()

        status, page = day.get("/labelers")
        self.assertEqual(status, 200)
        self.assertIn("left 2026-05-15: moved (recorded by Lead)", page)
        self.assertIn("left date not recorded: moved (recorded by Lead)", page)
        self.assertNotRegex(page, r"left \d{4}-\d{2}-\d{2}T")

        status, sheet = day.get("/labelers/print")
        self.assertEqual(status, 200)
        self.assertIn("left 2026-05-15: moved (recorded by Lead)", sheet)
        self.assertNotRegex(sheet, r"left \d{4}-\d{2}-\d{2}T")

        status, text = day.get("/labelers.csv")
        self.assertEqual(status, 200)
        rows = {r["labeler"]: r for r in csv.DictReader(io.StringIO(text))}
        self.assertEqual(
            rows["Sara6114"]["standing"],
            "left 2026-05-15: moved (recorded by Lead)",
        )
        self.assertEqual(
            rows["Omar6114"]["standing"],
            "left date not recorded: moved (recorded by Lead)",
        )

    def test_issuing_unfinished_month_warns_like_late_issue(self) -> None:
        store = self.day.store
        store.set_fiscal_start_month(1, actor="Lead")
        early = store.issue_period(
            "month",
            "2026-05",
            issuer="Lead",
            issued_date="2026-05-20",
            note="May so far.",
        )
        assert early is not None
        warning = (
            "Warning: issue date 2026-05-20 is before this month "
            "ends (2026-05-31); the month had not finished when "
            "issued; recorded as entered."
        )
        self.assertIn(warning, early["report_md"].decode("utf-8"))
        payload = json.loads(early["report_json"])
        self.assertEqual(payload["issue_date_warning"], warning)

        after = store.issue_period(
            "month",
            "2026-04",
            issuer="Lead",
            issued_date="2026-05-01",
            note="April done.",
        )
        assert after is not None
        self.assertNotIn("Warning:", after["report_md"].decode("utf-8"))
        self.assertIsNone(json.loads(after["report_json"])["issue_date_warning"])


if __name__ == "__main__":
    unittest.main()
