"""Guideline instruction-version guards.

Duplicate attach must be refused and must not overwrite the recorded
citation correction; activation/withdrawal actor (and date/reason)
must be visible; duplicate labels refused; label order must not
matter; blank version_id refusal must name the field.
"""

import unittest
import urllib.parse

from labelward.importers import parse_csv
from labelward.store import Store, StoreError
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral"]


def make_batch(store: Store, name: str = "Guide166 batch") -> int:
    result = parse_csv("id,text\n1,one\n2,two\n", LABELS)
    assert not result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    if batch_id is None:
        raise AssertionError("clean import created no batch")
    return int(batch_id)


class Guide166StoreTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)

    def test_duplicate_attach_refused_and_history_preserved(self) -> None:
        iset = self.store.create_instruction_set(
            "Guide166", LABELS, "v1 text", "Lead166"
        )
        v1 = iset["versions"][0]
        batch = make_batch(self.store)
        self.store.attach_instructions(batch, v1["id"], "Lead166")
        v2 = self.store.add_instruction_version(
            iset["id"], "v2 text", "clarify166", "Lead166"
        )
        self.store.activate_instruction_version(
            v2["id"], "Activator166", activated_date="2028-01-15"
        )
        self.store.attach_instructions(
            batch, v2["id"], "Lead166", "work166 followed v2"
        )
        with self.assertRaises(StoreError) as ctx:
            self.store.attach_instructions(batch, v2["id"], "Lead166", "duplicate166")
        self.assertIn("already", str(ctx.exception).lower())
        correction = self.store.batch_instructions(self.store.get_batch(batch))[
            "citation_correction"
        ]
        self.assertIsNotNone(correction)
        self.assertIn(
            "citation corrected from Guide166 version 1 to "
            "Guide166 version 2: work166 followed v2",
            correction["detail"],
        )
        self.assertNotIn("duplicate166", correction["detail"])

    def test_duplicate_labels_refused_named_nothing_created(self) -> None:
        with self.assertRaises(StoreError) as ctx:
            self.store.create_instruction_set(
                "Dup166", ["cat", "cat", "dog"], "text", "Lead166"
            )
        self.assertIn("duplicate", str(ctx.exception).lower())
        self.assertIn("cat", str(ctx.exception))
        self.assertEqual(self.store.list_instruction_sets(), [])

    def test_same_labels_different_order_attach(self) -> None:
        iset = self.store.create_instruction_set(
            "Reordered166", ["neutral", "positive", "negative"], "text", "Lead166"
        )
        batch = make_batch(self.store)
        attached = self.store.attach_instructions(
            batch, iset["versions"][0]["id"], "Lead166"
        )
        self.assertEqual(attached["set_name"], "Reordered166")


class Guide166ScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.addCleanup(self.day.close)
        self.store = self.day.store

    def err(self, location: str | None) -> str:
        q = urllib.parse.parse_qs(urllib.parse.urlparse(location or "").query)
        return (q.get("err") or [""])[0]

    def test_activation_and_withdraw_actor_shown(self) -> None:
        iset = self.store.create_instruction_set(
            "Guide166", LABELS, "v1 text", "Lead166"
        )
        v2 = self.store.add_instruction_version(
            iset["id"], "v2 text", "clarify166", "Lead166"
        )
        self.store.activate_instruction_version(
            v2["id"], "Activator166", activated_date="2028-01-15"
        )
        v3 = self.store.add_instruction_version(
            iset["id"], "v3 draft", "draft166", "Lead166"
        )
        self.store.withdraw_instruction_version(
            v3["id"], "Withdrawer166", "mistake166 draft"
        )
        status, page = self.day.get("/instructions")
        self.assertEqual(status, 200)
        self.assertIn("Activator166", page)
        self.assertIn("2028-01-15", page)
        self.assertIn("Withdrawer166", page)
        self.assertIn("mistake166 draft", page)

    def test_blank_version_id_refusal_names_field(self) -> None:
        batch = make_batch(self.store)
        status, _, location = self.day.post_form(
            f"/batch/{batch}/instructions",
            {"version_id": "", "actor": "Lead166", "reason": ""},
            referer=f"/batch/{batch}",
        )
        self.assertEqual(status, 303)
        self.assertIn("version", self.err(location).lower())
        self.assertNotIn("invalid literal", self.err(location))

    def test_reordered_set_offered_on_batch_screen(self) -> None:
        self.store.create_instruction_set(
            "Reordered166", ["neutral", "positive", "negative"], "text", "Lead166"
        )
        batch = make_batch(self.store)
        status, page = self.day.get(f"/batch/{batch}")
        self.assertEqual(status, 200)
        self.assertIn("Reordered166 version 1", page)


if __name__ == "__main__":
    unittest.main()
