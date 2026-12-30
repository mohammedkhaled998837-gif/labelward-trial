"""A project name typed with a control character is refused by name.

Whitespace-like control characters (VT, FF, NEL) used to vanish in
canonicalisation, so the clean spelling was stored silently; an
internal non-whitespace control character was stored invisibly.
Every door that takes a typed project name -- creating, renaming,
a new project named at import, and a new project named when a
batch changes project -- refuses the raw value, naming the field
and the U+XXXX code, and saves nothing. Tab stays allowed and
Arabic names pass whole.
"""

import unittest
from typing import cast

from labelward.importers import parse_csv
from labelward.store import Store, StoreError

LABELS = ["positive", "negative"]


class ProjectNameControlCharsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)

    def import_batch(self, answer: str) -> int | None:
        result = parse_csv("id,text\n1,hello\n", LABELS)
        self.assertEqual(result["errors"], [])
        batch_id, _ = self.store.create_batch_from_import(
            "Batch",
            "classification",
            LABELS,
            "csv",
            result,
            recorded_date="2027-04-10",
            project_answer=answer,
            project_actor="Lead",
        )
        return cast(int | None, batch_id)

    def test_create_refuses_control_chars_and_saves_nothing(self) -> None:
        cases = [
            ("Alpha\x0b", "U+000B"),
            ("\x0cBeta", "U+000C"),
            ("Gamma\x85", "U+0085"),
            ("Delta\x01One", "U+0001"),
        ]
        for name, code in cases:
            with self.subTest(code=code):
                with self.assertRaises(StoreError) as ctx:
                    self.store.create_project(name, "Lead")
                self.assertIn("project name", str(ctx.exception))
                self.assertIn(code, str(ctx.exception))
                self.assertEqual(self.store.list_projects(), [])

    def test_create_arabic_name_with_tab_stored(self) -> None:
        project = self.store.create_project("مشروع\tالدعم", "Lead")
        self.assertEqual(project["name"], "مشروع الدعم")
        self.assertEqual(len(self.store.list_projects()), 1)

    def test_rename_refuses_control_chars_and_keeps_old_name(self) -> None:
        project = self.store.create_project("Alpha", "Lead")
        for name, code in [("Alpha\x0b", "U+000B"), ("\x85Alpha", "U+0085")]:
            with self.subTest(code=code):
                with self.assertRaises(StoreError) as ctx:
                    self.store.rename_project(project["id"], name, "Lead")
                self.assertIn("project name", str(ctx.exception))
                self.assertIn(code, str(ctx.exception))
                rows = self.store.list_projects()
                self.assertEqual([row["name"] for row in rows], ["Alpha"])
        self.store.rename_project(project["id"], "مشروع", "Lead")
        self.assertEqual(self.store.list_projects()[0]["name"], "مشروع")

    def test_import_new_project_refuses_and_imports_nothing(self) -> None:
        with self.assertRaises(StoreError) as ctx:
            self.import_batch("new:Alpha\x0b")
        self.assertIn("project name", str(ctx.exception))
        self.assertIn("U+000B", str(ctx.exception))
        self.assertEqual(self.store.list_projects(), [])
        self.assertEqual(self.store.list_batches(), [])

    def test_assign_new_project_refuses_and_changes_nothing(self) -> None:
        batch_id = self.import_batch("none")
        if batch_id is None:
            self.fail("clean import created no batch")
        with self.assertRaises(StoreError) as ctx:
            self.store.assign_batch_project(
                batch_id, "new:\x85Alpha", "Lead", "grouping"
            )
        self.assertIn("project name", str(ctx.exception))
        self.assertIn("U+0085", str(ctx.exception))
        self.assertEqual(self.store.list_projects(), [])
        batch = self.store.get_batch(batch_id)
        if batch is None:
            self.fail("batch vanished")
        self.assertIsNone(batch["project_id"])


if __name__ == "__main__":
    unittest.main()
