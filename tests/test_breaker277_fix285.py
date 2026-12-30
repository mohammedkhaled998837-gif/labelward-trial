"""Adjudication, ghost-request, and identity guards.

1. Adjudication bypass: agreed / single / blank tasks must not take an
   adjudicated final from the screen; only a real disagreement (or
   changing an existing adjudication) may.
2. Ghost POSTs: named not-found refusal, never a dropped connection
   (TypeError) and never silent 303 success.
3. Identity/chronology/huge: labeler and label identity is canonical
   (NFC, zero-width removed, case-insensitive), left-before-joined is
   refused naming both dates, huge label/batch/labeler names refused
   naming length and limit with nothing saved.
"""

import pathlib
import re
import unittest
import urllib.parse

from labelward.importers import parse_label_studio
from labelward.store import Store, StoreError
from tests.http_helper import HttpDay

FIXTURES = pathlib.Path(__file__).resolve().parent.parent / "fixtures"
LABELS = ["positive", "negative", "neutral"]


def seed(store: Store) -> int:
    content = (FIXTURES / "clean/label-studio-export.json").read_text(encoding="utf-8")
    result = parse_label_studio(
        content,
        LABELS,
        annotator_map={"11": "Sara285", "12": "Omar285"},
        date_field="received_date",
    )
    batch_id: int | None
    batch_id, _ = store.create_batch_from_import(
        "Batch285",
        "classification",
        LABELS,
        "label_studio",
        result,
        content_hash="breaker285-seed",
    )
    if batch_id is None:
        raise AssertionError("seed import created no batch")
    return batch_id


class AdjudicationBypass285Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.addCleanup(self.day.close)
        self.batch_id = seed(self.day.store)
        self.items = {
            i["external_id"]: i for i in self.day.store.list_items(self.batch_id)
        }

    def adjudicate(
        self, external_id: str, label: str = "negative"
    ) -> tuple[int, str, str | None]:
        # Carry the page's current-state token like the screen form
        # does: a tokenless POST may not overwrite an
        # existing adjudication.
        item_id = self.items[external_id]["id"]
        _, page = self.day.get(f"/item/{item_id}")
        fields = {"final_label": label, "reason": "why285", "adjudicator": "Lead285"}
        match = re.search(r'name="expected" value="([^"]+)"', page)
        if match:
            fields["expected"] = match.group(1)
        return self.day.post_form(f"/item/{item_id}/adjudicate", fields)

    def test_agreed_task_refused_final_stays_agreed(self) -> None:
        # Task 1: both labelers agree.
        state = self.day.store.item_state(self.items["1"]["id"])
        self.assertEqual(state["final"]["provenance"], "agreed")
        status, body, location = self.adjudicate("1")
        self.assertEqual(status, 303)
        if location is None:
            raise AssertionError("redirect without a Location header")
        self.assertIn("err=", location)
        self.assertIn("agree", location.lower())
        state = self.day.store.item_state(self.items["1"]["id"])
        self.assertEqual(state["final"]["provenance"], "agreed")
        self.assertIsNone(state["adjudication"])

    def test_single_task_refused_points_to_accept_single(self) -> None:
        state = self.day.store.item_state(self.items["11"]["id"])
        self.assertEqual(len(state["active_submissions"]), 1)
        status, body, location = self.adjudicate("11")
        self.assertEqual(status, 303)
        if location is None:
            raise AssertionError("redirect without a Location header")
        self.assertIn("err=", location)
        self.assertIn("single", location.lower())
        state = self.day.store.item_state(self.items["11"]["id"])
        self.assertIsNone(state["adjudication"])

    def test_real_disagreement_still_adjudicates_and_changes(self) -> None:
        status, _, _ = self.adjudicate("5")
        self.assertEqual(status, 303)
        # Changing an existing adjudication stays possible.
        status, _, _ = self.adjudicate("5", label="positive")
        self.assertEqual(status, 303)
        state = self.day.store.item_state(self.items["5"]["id"])
        self.assertEqual(state["final"]["label"], "positive")
        self.assertEqual(state["final"]["provenance"], "adjudicated")


class GhostPost285Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.addCleanup(self.day.close)
        self.batch_id = seed(self.day.store)

    def test_ghost_posts_named_not_found_no_crash_no_silent(self) -> None:
        ghost = 999285
        cases = [
            (
                f"/item/{ghost}/adjudicate",
                {"final_label": "negative", "reason": "r", "adjudicator": "L"},
            ),
            (
                f"/item/{ghost}/correct-final",
                {
                    "final_label": "negative",
                    "new_fact": "f",
                    "reason": "r",
                    "corrected_by": "L",
                },
            ),
            (f"/assignment/{ghost}/submit", {"label": "positive"}),
            (f"/assignment/{ghost}/withdraw", {"actor": "L"}),
            (f"/assignment/{ghost}/remove", {}),
            (f"/batch/{ghost}/labels/add", {"label": "x285", "actor": "L"}),
            (
                f"/batch/{ghost}/send-back-below-bar",
                {"reason": "r", "requested_by": "L"},
            ),
            (f"/batch/{ghost}/quality-bar", {"percent": "50", "set_by": "L"}),
            (f"/batch/{ghost}/clear-quality-bar", {"actor": "L"}),
            (f"/batch/{ghost}/rename", {"name": "Ghost285"}),
            (f"/labelers/{ghost}/rename", {"name": "Ghost285"}),
            ("/labelers/remove", {"labeler_id": str(ghost)}),
        ]
        for path, fields in cases:
            with self.subTest(path=path):
                status, body, location = self.day.post_form(path, fields)
                self.assertEqual(status, 303, (path, status, body[:200]))
                if location is None:
                    raise AssertionError("redirect without a Location header")
                self.assertIn("err=", location, (path, location))
                self.assertIn(
                    "not found",
                    urllib.parse.unquote(location).lower(),
                    (path, location),
                )


class Identity285Test(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)
        self.batch_id = seed(self.store)

    def test_labeler_identity_canonical_case_zw_nfc(self) -> None:
        first, created = self.store.add_labeler("Ana285")
        self.assertTrue(created)
        for variant in (
            "ana285",
            "ANA285",
            "Ana\u200b285",
            "A\u0301na285",
            "\u00c1na285",
        ):
            # Á variants differ from Ana by accent: only case/ZW of the
            # same spelling collapse; accented pair collapse together.
            labeler, created = self.store.add_labeler(variant)
            if variant in ("ana285", "ANA285", "Ana\u200b285"):
                self.assertFalse(created, variant)
                self.assertEqual(labeler["id"], first["id"], variant)
        names = [entry["name"] for entry in self.store.list_labelers()]
        self.assertEqual(names.count("Ana285"), 1)
        accented = [n for n in names if n.endswith("na285") and n != "Ana285"]
        self.assertEqual(len(accented), 1, names)

    def test_label_identity_case_and_huge_refused(self) -> None:
        with self.assertRaises(StoreError):
            self.store.add_label(self.batch_id, "POSITIVE", "Lead285")
        with self.assertRaises(StoreError) as ctx:
            self.store.add_label(self.batch_id, "x" * 100007, "Lead285")
        self.assertIn("100007", str(ctx.exception))
        self.assertEqual(self.store.get_batch(self.batch_id)["label_set"], LABELS)

    def test_huge_labeler_name_refused_nothing_saved(self) -> None:
        before = len(self.store.list_labelers())
        with self.assertRaises(StoreError) as ctx:
            self.store.add_labeler("y" * 100007)
        self.assertIn("100007", str(ctx.exception))
        self.assertEqual(len(self.store.list_labelers()), before)

    def test_left_before_joined_refused_naming_dates(self) -> None:
        labeler, _ = self.store.add_labeler("Chrono285", joined_date="2027-06-01")
        with self.assertRaises(StoreError) as ctx:
            self.store.mark_labeler_left(
                labeler["id"], "left285", "Lead285", left_date="2027-01-01"
            )
        message = str(ctx.exception)
        self.assertIn("2027-01-01", message)
        self.assertIn("2027-06-01", message)
        self.assertEqual(self.store.get_labeler(labeler["id"])["status"], "active")


class HugeRename285Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.addCleanup(self.day.close)
        self.batch_id = seed(self.day.store)

    def test_huge_batch_and_labeler_rename_refused(self) -> None:
        status, body, location = self.day.post_form(
            f"/batch/{self.batch_id}/rename", {"name": "b" * 50007}
        )
        self.assertEqual(status, 303)
        if location is None:
            raise AssertionError("redirect without a Location header")
        self.assertIn("err=", location)
        self.assertIn("50007", location)
        self.assertEqual(self.day.store.get_batch(self.batch_id)["name"], "Batch285")
        labeler = self.day.store.list_labelers()[0]
        status, body, location = self.day.post_form(
            f"/labelers/{labeler['id']}/rename", {"name": "c" * 100007}
        )
        self.assertEqual(status, 303)
        if location is None:
            raise AssertionError("redirect without a Location header")
        self.assertIn("err=", location)
        self.assertIn("100007", location)
        self.assertEqual(
            self.day.store.get_labeler(labeler["id"])["name"], labeler["name"]
        )


if __name__ == "__main__":
    unittest.main()
