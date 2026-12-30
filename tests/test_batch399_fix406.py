"""Batch identity and rework-text limits.

1. Batch identity is canonical (NFC, zero-width removed,
   case-insensitive) on import and rename, like projects/labelers:
   look-alike spellings must not split one batch into two, and the
   refusal names the existing batch. A new project named at import
   gets the same identity check.
2. Rework reason / edited rework note cap at 50,000 characters like
   the adjudication reason; refusals name length and limit and
   nothing is saved or sent back.
3. Also: a non-numeric overlap count is refused naming the field,
   not with a raw int() error.
"""

import unittest

from labelward.importers import parse_csv
from labelward.store import Store, StoreError

LABELS = ["positive", "negative"]


def import_batch(
    store: Store, name: str, task_id: str = "T406", **kw: str | None
) -> tuple[int, int]:
    content = f"id,text\n{task_id},hello406\n"
    result = parse_csv(content, LABELS)
    assert len(result["items"]) == 1, result
    batch_id, count = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result, **kw
    )
    if batch_id is None:
        raise AssertionError("import created no batch")
    return batch_id, count


class BatchIdentity406Test(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)

    def test_case_and_zwsp_duplicate_import_refused(self) -> None:
        batch_id, _ = import_batch(self.store, "Base406")
        for variant in ("BASE406", "Base\u200b406", " Base406 "):
            with self.assertRaises(StoreError) as ctx:
                import_batch(self.store, variant, task_id="T406b")
            self.assertIn("Base406", str(ctx.exception))
            self.assertIn(str(batch_id), str(ctx.exception))
        self.assertEqual(len(self.store.list_batches()), 1)

    def test_nfd_stored_canonical_and_nfc_duplicate_refused(self) -> None:
        batch_id, _ = import_batch(self.store, "Cafe\u0301406")  # NFD
        batch = self.store.get_batch(batch_id)
        if batch is None:
            self.fail("imported batch missing")
        self.assertEqual(batch["name"], "Caf\u00e9406")  # NFC
        with self.assertRaises(StoreError):
            import_batch(self.store, "Caf\u00e9406", task_id="T406c")
        self.assertEqual(len(self.store.list_batches()), 1)

    def test_huge_batch_name_import_refused(self) -> None:
        with self.assertRaises(StoreError) as ctx:
            import_batch(self.store, "b" * 5000)
        self.assertIn("5000", str(ctx.exception))
        self.assertIn("300", str(ctx.exception))
        self.assertEqual(self.store.list_batches(), [])

    def test_rename_to_lookalike_of_other_refused(self) -> None:
        import_batch(self.store, "cls406")
        other_id, _ = import_batch(self.store, "empty406", task_id="T406d")
        for variant in ("CLS406", "cls\u200b406"):
            with self.assertRaises(StoreError) as ctx:
                self.store.rename_batch(other_id, variant)
            self.assertIn("cls406", str(ctx.exception))
        other = self.store.get_batch(other_id)
        if other is None:
            self.fail("second batch missing")
        self.assertEqual(other["name"], "empty406")
        # Renaming to a canonical spelling of its own name is fine
        # and stores the canonical text.
        self.store.rename_batch(other_id, "Empty\u200b406")
        other = self.store.get_batch(other_id)
        if other is None:
            self.fail("second batch missing after rename")
        self.assertEqual(other["name"], "Empty406")

    def test_new_project_at_import_identity_checked(self) -> None:
        self.store.create_project("Proj406", "Lead406")
        with self.assertRaises(StoreError) as ctx:
            import_batch(
                self.store,
                "Batch406p",
                project_answer="new:Proj\u200b406",
                project_actor="Lead406",
            )
        self.assertIn("Proj406", str(ctx.exception))
        self.assertEqual(self.store.list_batches(), [])
        self.assertEqual(len(self.store.list_projects()), 1)


class ReworkReason406Test(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)
        self.batch_id, _ = import_batch(self.store, "Rework406")
        sara, _ = self.store.add_labeler("Sara406")
        self.store.assign_batch(self.batch_id, [sara["id"]], 0)
        self.assignment = self.store.assignments_for_labeler(sara["id"])[0]
        self.store.submit(
            self.assignment["id"], [{"label": "positive", "bbox": None, "coord": None}]
        )

    def test_huge_rework_reason_refused_nothing_sent_back(self) -> None:
        with self.assertRaises(StoreError) as ctx:
            self.store.request_rework(self.assignment["id"], "r" * 100406, "Lead406")
        self.assertIn("100406", str(ctx.exception))
        self.assertIn("50000", str(ctx.exception))
        after = self.store.get_assignment(self.assignment["id"])
        if after is None:
            self.fail("assignment missing after refused rework")
        self.assertEqual(after["status"], "submitted")
        self.assertIsNone(after["open_rework"])
        # Exactly at the limit is accepted.
        self.store.request_rework(self.assignment["id"], "r" * 50000, "Lead406")
        after = self.store.get_assignment(self.assignment["id"])
        if after is None or after["open_rework"] is None:
            self.fail("open rework missing at the limit")
        self.assertEqual(len(after["open_rework"]["reason"]), 50000)

    def test_huge_edited_rework_note_refused_note_kept(self) -> None:
        self.store.request_rework(self.assignment["id"], "fix406", "Lead406")
        with self.assertRaises(StoreError) as ctx:
            self.store.edit_rework_note(self.assignment["id"], "n" * 100406, "Lead406")
        self.assertIn("100406", str(ctx.exception))
        self.assertIn("50000", str(ctx.exception))
        after = self.store.get_assignment(self.assignment["id"])
        if after is None or after["open_rework"] is None:
            self.fail("open rework missing after refused edit")
        self.assertEqual(after["open_rework"]["reason"], "fix406")


class OverlapMinor406Test(unittest.TestCase):
    def test_non_numeric_overlap_named_refusal(self) -> None:
        store = Store(":memory:")
        self.addCleanup(store.close)
        batch_id, _ = import_batch(store, "Overlap406")
        sara, _ = store.add_labeler("Sara406")
        with self.assertRaises(StoreError) as ctx:
            store.assign_batch(batch_id, [sara["id"]], "abc406")
        self.assertIn("overlap", str(ctx.exception))
        self.assertIn("abc406", str(ctx.exception))
        self.assertNotIn("invalid literal", str(ctx.exception))
        self.assertEqual(store.assignments_for_labeler(sara["id"]), [])


if __name__ == "__main__":
    unittest.main()
