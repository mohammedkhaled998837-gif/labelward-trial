"""Project actors and reasons typed with control characters refused.

The project name was already guarded, but who creates or renames a
project, the rename reason, and the actor + written reason on merge,
unmerge, withdraw, restore, and changing a batch's project passed
through strip only: VT/FF/NEL at either end vanished and the clean
spelling was stored silently in project history, and an internal
control character was stored invisibly. Every door now reads the
value as typed and refuses naming the field and the U+XXXX code,
changing nothing. Tab stays allowed, CR/LF stay allowed in the
written reason only, and Arabic passes whole.

Worked example: two clean projects and one batch in the first;
poisoned attempts at every door leave projects = 2, the batch where
it was, and history rows unchanged; clean Arabic actor with a
two-line CRLF reason then merges (history +1), unmerges (+1),
withdraws the batch-free project (+1), and restores it (+1).
"""

import unittest
from collections.abc import Callable

from labelward.importers import parse_csv
from labelward.store import Store, StoreError

LABELS = ["positive", "negative"]


class ProjectActorControlCharsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)

    def import_batch(self, answer: str) -> int:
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
        if batch_id is None:
            self.fail("clean import created no batch")
        return int(batch_id)

    def history_count(self) -> int:
        return len(self.store.project_history())

    def test_create_actor_refused_and_nothing_created(self) -> None:
        cases = [
            ("\x0bسارة", "U+000B"),
            ("سارة\x0c", "U+000C"),
            ("\x85Lead", "U+0085"),
            ("Le\x01ad", "U+0001"),
            ("Lead\n", "U+000A"),
        ]
        for actor, code in cases:
            with self.subTest(code=code):
                with self.assertRaises(StoreError) as ctx:
                    self.store.create_project("Alpha", actor)
                self.assertIn("who creates the project", str(ctx.exception))
                self.assertIn(code, str(ctx.exception))
                self.assertEqual(self.store.list_projects(), [])
        project = self.store.create_project("Alpha", "سارة\tعمر")
        self.assertEqual(project["created_by"], "سارة\tعمر")
        self.assertEqual(len(self.store.list_projects()), 1)

    def test_rename_actor_and_reason_refused_old_kept(self) -> None:
        project = self.store.create_project("Alpha", "Lead")
        before = self.history_count()
        with self.assertRaises(StoreError) as ctx:
            self.store.rename_project(project["id"], "Beta", "\x0bLead")
        self.assertIn("who renames the project", str(ctx.exception))
        self.assertIn("U+000B", str(ctx.exception))
        with self.assertRaises(StoreError) as ctx:
            self.store.rename_project(project["id"], "Beta", "Lead", "سبب\x01مخفي")
        self.assertIn("written reason", str(ctx.exception))
        self.assertIn("U+0001", str(ctx.exception))
        rows = self.store.list_projects()
        self.assertEqual([row["name"] for row in rows], ["Alpha"])
        self.assertEqual(self.history_count(), before)
        renamed = self.store.rename_project(
            project["id"], "Beta", "سارة", "سطر أول\r\nسطر ثانٍ"
        )
        self.assertEqual(renamed["name"], "Beta")
        self.assertEqual(self.history_count(), before + 1)

    def test_merge_unmerge_withdraw_restore_actor_reason_refused(self) -> None:
        alpha = self.store.create_project("Alpha", "Lead")
        beta = self.store.create_project("Beta", "Lead")
        batch_id = self.import_batch(f"existing:{alpha['id']}")
        before = self.history_count()

        poisoned: list[tuple[Callable[[], object], str, str]] = [
            (
                lambda: self.store.merge_projects(
                    alpha["id"], beta["id"], "Lead\x85", "grouping"
                ),
                "who merges projects",
                "U+0085",
            ),
            (
                lambda: self.store.merge_projects(
                    alpha["id"], beta["id"], "Lead", "\x0cgrouping"
                ),
                "written reason",
                "U+000C",
            ),
            (
                lambda: self.store.assign_batch_project(
                    batch_id, f"existing:{beta['id']}", "\x0bLead", "move"
                ),
                "who changes a batch's project",
                "U+000B",
            ),
            (
                lambda: self.store.assign_batch_project(
                    batch_id, f"existing:{beta['id']}", "Lead", "move\x01"
                ),
                "written reason",
                "U+0001",
            ),
        ]
        for attempt, field, code in poisoned:
            with self.subTest(field=field, code=code):
                with self.assertRaises(StoreError) as ctx:
                    attempt()
                self.assertIn(field, str(ctx.exception))
                self.assertIn(code, str(ctx.exception))
        batch = self.store.get_batch(batch_id)
        if batch is None:
            self.fail("batch vanished")
        self.assertEqual(batch["project_id"], alpha["id"])
        self.assertEqual(self.history_count(), before)

        # Clean Arabic actor and two-line reason merge, then poisoned
        # unmerge is refused and the merge stands.
        self.store.merge_projects(
            alpha["id"], beta["id"], "سارة", "دمج\r\nلأنه نفس الشغل"
        )
        self.assertEqual(self.history_count(), before + 1)
        batch = self.store.get_batch(batch_id)
        if batch is None:
            self.fail("batch vanished")
        self.assertEqual(batch["project_id"], beta["id"])
        with self.assertRaises(StoreError) as ctx:
            self.store.unmerge_project(alpha["id"], "Lead", "undo\x7f")
        self.assertIn("written reason", str(ctx.exception))
        self.assertIn("U+007F", str(ctx.exception))
        self.assertEqual(self.history_count(), before + 1)
        self.store.unmerge_project(alpha["id"], "سارة", "رجوع")
        self.assertEqual(self.history_count(), before + 2)

        # Withdraw needs a batch-free project: gamma.
        gamma = self.store.create_project("Gamma", "Lead")
        before = self.history_count()
        with self.assertRaises(StoreError) as ctx:
            self.store.withdraw_project(gamma["id"], "\x85Lead", "closed")
        self.assertIn("who withdraws a project", str(ctx.exception))
        self.assertIn("U+0085", str(ctx.exception))
        self.assertEqual(self.history_count(), before)
        self.store.withdraw_project(gamma["id"], "سارة", "اتقفل\r\nخلاص")
        self.assertEqual(self.history_count(), before + 1)
        with self.assertRaises(StoreError) as ctx:
            self.store.restore_project(gamma["id"], "Lead\n", "back")
        self.assertIn("who restores a project", str(ctx.exception))
        self.assertIn("U+000A", str(ctx.exception))
        self.assertEqual(self.history_count(), before + 1)
        restored = self.store.restore_project(gamma["id"], "سارة", "رجع")
        self.assertIsNone(restored["withdrawn_at"])
        self.assertEqual(self.history_count(), before + 2)


if __name__ == "__main__":
    unittest.main()
