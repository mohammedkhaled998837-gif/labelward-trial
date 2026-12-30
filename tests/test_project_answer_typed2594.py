"""The typed project answer is read as typed, at import and on change.

Both doors used to strip() the answer and read the existing-project
id with raw int(): ``existing:1_0`` silently landed in project 10,
``existing:+1`` in project 1, and whitespace control characters
around the answer or the id vanished -- a project nobody chose.
Those spellings are refused by name (U+XXXX for a control
character), importing 0 / changing nothing. Plain ids, Arabic-Indic
digits, and space/tab padding keep working.
"""

import unittest

from labelward.importers import parse_csv
from labelward.store import Store, StoreError

LABELS = ["positive", "negative"]


class ProjectAnswerTypedTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)
        for number in range(1, 11):
            self.store.create_project(f"Project {number}", "Lead")

    def import_batch(self, answer: str, name: str = "Batch") -> int | None:
        result = parse_csv("id,text\n1,hello\n", LABELS)
        self.assertEqual(result["errors"], [])
        batch_id: int | None
        batch_id, _ = self.store.create_batch_from_import(
            name,
            "classification",
            LABELS,
            "csv",
            result,
            recorded_date="2027-04-10",
            project_answer=answer,
            project_actor="Lead",
        )
        return batch_id

    def batch_project(self, batch_id: int | None) -> int | None:
        if batch_id is None:
            self.fail("clean import created no batch")
        batch = self.store.get_batch(batch_id)
        if batch is None:
            self.fail("batch vanished")
        project_id = batch["project_id"]
        if project_id is not None and not isinstance(project_id, int):
            self.fail("project id is not a number")
        return project_id

    def test_import_refuses_typed_spellings_and_imports_nothing(self) -> None:
        cases = [
            ("existing:1_0", "1_0"),
            ("existing:+1", "+1"),
            ("existing: 1", "existing: 1"),
            ("\x0bexisting:1", "U+000B"),
            ("existing:\x851", "U+0085"),
            ("existing:1\x0c", "U+000C"),
        ]
        for answer, named in cases:
            with self.subTest(answer=repr(answer)):
                with self.assertRaises(StoreError) as ctx:
                    self.import_batch(answer)
                self.assertIn(named, str(ctx.exception))
                self.assertIn("0 imported", str(ctx.exception))
                self.assertEqual(self.store.list_batches(), [])

    def test_import_plain_and_arabic_id_land_in_chosen_project(self) -> None:
        self.assertEqual(self.batch_project(self.import_batch("existing:١")), 1)
        self.assertEqual(
            self.batch_project(self.import_batch(" existing:2\t", "Second")), 2
        )
        self.assertEqual(len(self.store.list_batches()), 2)

    def test_change_refuses_typed_spellings_and_changes_nothing(self) -> None:
        batch_id = self.import_batch("none")
        if batch_id is None:
            self.fail("clean import created no batch")
        cases = [
            ("existing:1_0", "1_0"),
            ("existing:+2", "+2"),
            ("\x0cexisting:2", "U+000C"),
            ("existing:2\x85", "U+0085"),
        ]
        for answer, named in cases:
            with self.subTest(answer=repr(answer)):
                with self.assertRaises(StoreError) as ctx:
                    self.store.assign_batch_project(
                        batch_id, answer, "Lead", "grouping"
                    )
                self.assertIn(named, str(ctx.exception))
                self.assertIsNone(self.batch_project(batch_id))
        self.store.assign_batch_project(batch_id, "existing:٢", "Lead", "grouping")
        self.assertEqual(self.batch_project(batch_id), 2)


if __name__ == "__main__":
    unittest.main()
