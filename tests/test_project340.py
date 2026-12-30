"""Project identity, limits, and named refusals.

1. Project identity is canonical (NFC, zero-width removed,
   case-insensitive) on create and rename, like labelers/labels.
2. Project names cap at 300 chars; issued-period notes cap at
   50,000; refusals name actual length and limit, nothing saved.
3. Silent/misleading paths: swap-with-self, undo ghost merge,
   merge ghost labeler, non-numeric ids get named refusals.
"""

import unittest
import urllib.parse

from labelward.store import Store, StoreError
from tests.http_helper import HttpDay


class ProjectIdentity340Test(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)

    def test_zwsp_and_case_duplicate_refused(self) -> None:
        self.store.create_project("Alpha340", "Lead340")
        for variant in ("Alpha\u200b340", "alpha340", " Alpha340 "):
            with self.assertRaises(StoreError) as ctx:
                self.store.create_project(variant, "Lead340")
            self.assertIn("Alpha340", str(ctx.exception))
        self.assertEqual(len(self.store.list_projects()), 1)

    def test_nfd_nfc_same_project_stored_canonical(self) -> None:
        project = self.store.create_project("Cafe\u0301340", "Lead340")  # NFD
        self.assertEqual(project["name"], "Caf\u00e9340")  # NFC
        with self.assertRaises(StoreError):
            self.store.create_project("Caf\u00e9340", "Lead340")
        self.assertEqual(len(self.store.list_projects()), 1)

    def test_rename_to_zwsp_variant_of_other_refused(self) -> None:
        alpha = self.store.create_project("Alpha340", "Lead340")
        self.store.create_project("Beta340", "Lead340")
        with self.assertRaises(StoreError) as ctx:
            self.store.rename_project(alpha["id"], "Beta\u200b340", "Lead340")
        self.assertIn("Beta340", str(ctx.exception))
        self.assertEqual(self.store.get_project(alpha["id"])["name"], "Alpha340")

    def test_huge_project_name_refused_create_and_rename(self) -> None:
        with self.assertRaises(StoreError) as ctx:
            self.store.create_project("p" * 5000, "Lead340")
        self.assertIn("5000", str(ctx.exception))
        self.assertIn("300", str(ctx.exception))
        self.assertEqual(self.store.list_projects(), [])
        project = self.store.create_project("Small340", "Lead340")
        with self.assertRaises(StoreError) as ctx:
            self.store.rename_project(project["id"], "p" * 5000, "Lead340")
        self.assertIn("5000", str(ctx.exception))
        self.assertEqual(self.store.get_project(project["id"])["name"], "Small340")
        # Exactly at the limit is accepted.
        ok = self.store.create_project("q" * 300, "Lead340")
        self.assertEqual(len(ok["name"]), 300)


class IssuedNote340Test(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)
        self.store.set_fiscal_start_month("1", "Lead340")

    def test_huge_note_refused_nothing_issued(self) -> None:
        with self.assertRaises(StoreError) as ctx:
            self.store.issue_period(
                "month",
                "2034-03",
                issuer="Lead340",
                issued_date="2034-04-01",
                note="n" * 100334,
            )
        self.assertIn("100334", str(ctx.exception))
        self.assertIn("50000", str(ctx.exception))
        self.assertEqual(self.store.list_issued_periods(), [])

    def test_note_at_limit_issues(self) -> None:
        report = self.store.issue_period(
            "month",
            "2034-03",
            issuer="Lead340",
            issued_date="2034-04-01",
            note="n" * 50000,
        )
        self.assertEqual(len(report["note"]), 50000)


class Minor340Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.addCleanup(self.day.close)
        self.store = self.day.store
        self.ana, _ = self.store.add_labeler("Ana340")
        self.ben, _ = self.store.add_labeler("Ben340")

    def err(self, location: str | None) -> str:
        return urllib.parse.unquote(location or "").lower()

    def test_swap_with_self_refused_named(self) -> None:
        status, _, location = self.day.post_form(
            "/labelers/swap",
            {
                "first_id": str(self.ana["id"]),
                "second_id": str(self.ana["id"]),
                "actor": "Lead340",
            },
        )
        self.assertEqual(status, 303)
        if location is None:
            self.fail("expected a redirect location")
        self.assertIn("err=", location)
        self.assertIn("same", self.err(location))
        self.assertEqual(self.store.get_labeler(self.ana["id"])["name"], "Ana340")

    def test_undo_ghost_merge_named_not_found(self) -> None:
        status, _, location = self.day.post_form(
            "/labelers/merge/999340/undo", {"actor": "Lead340"}
        )
        self.assertEqual(status, 303)
        if location is None:
            self.fail("expected a redirect location")
        self.assertIn("err=", location)
        self.assertIn("not found", self.err(location))

    def test_merge_ghost_labeler_named_not_found(self) -> None:
        status, _, location = self.day.post_form(
            "/labelers/merge",
            {"keep_id": str(self.ana["id"]), "merged_id": "999340", "actor": "Lead340"},
        )
        self.assertEqual(status, 303)
        if location is None:
            self.fail("expected a redirect location")
        self.assertIn("err=", location)
        self.assertIn("999340", self.err(location))
        self.assertIn("not found", self.err(location))

    def test_nonnumeric_ids_named_no_raw_valueerror(self) -> None:
        for path, fields in (
            (
                "/labelers/swap",
                {
                    "first_id": "abc340",
                    "second_id": str(self.ben["id"]),
                    "actor": "Lead340",
                },
            ),
            (
                "/periods/withdraw",
                {"report_id": "abc340", "reason": "r", "actor": "Lead340"},
            ),
        ):
            with self.subTest(path=path):
                status, _, location = self.day.post_form(path, fields)
                self.assertEqual(status, 303)
                if location is None:
                    self.fail("expected a redirect location")
                self.assertIn("err=", location)
                message = self.err(location)
                self.assertIn("abc340", message)
                self.assertNotIn("invalid literal", message)


if __name__ == "__main__":
    unittest.main()
