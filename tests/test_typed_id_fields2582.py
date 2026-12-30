"""Typed POST id field spellings (user day step 2 and id forms).

Worked example: the unannotated fixture batch has 3 tasks and ten
labelers exist, so a typed ``1_0`` read by raw ``int()`` lands on
labeler 10, a real person nobody ticked. Every non-plain spelling
must refuse by name and assign/remove nothing. Arabic-Indic digits
and space/tab padding are the same id typed plainly: assigning
labelers 1 and 2 with overlap 1 creates 3 primary + 1 overlap = 4
assignments.
"""

import hashlib
import pathlib
import unittest
import urllib.parse

from labelward.importers import parse_label_studio
from tests.http_helper import HttpDay

FIXTURES = pathlib.Path(__file__).resolve().parent.parent / "fixtures"
LABELS = ["positive", "negative", "neutral"]


class TypedIdFieldsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        content = (FIXTURES / "edge" / "unannotated-batch.json").read_text(
            encoding="utf-8"
        )
        result = parse_label_studio(
            content, LABELS, annotator_map={}, label_from_name="sentiment"
        )
        batch_id, _ = self.store.create_batch_from_import(
            "typed ids",
            "classification",
            LABELS,
            "label_studio",
            result,
            content_hash=hashlib.sha256(content.encode()).hexdigest(),
        )
        if batch_id is None:
            raise AssertionError("import created no batch")
        self.batch_id = batch_id
        self.labeler_ids = [
            self.store.add_labeler(name)[0]["id"]
            for name in ["سارة (Sara)", "عمر (Omar)"]
            + [f"Labeler {n}" for n in range(3, 11)]
        ]

    def tearDown(self) -> None:
        self.day.close()

    def assignment_count(self) -> int:
        return sum(
            len(self.store.assignments_for_labeler(labeler_id))
            for labeler_id in self.labeler_ids
        )

    def test_poisoned_assign_labeler_ids_refused_named(self) -> None:
        for typed, named in [
            ("1_0", "1_0"),
            ("+1", "+1"),
            ("\x0b1", "U+000B"),
            ("1\x85", "U+0085"),
            ("1\x012", "U+0001"),
        ]:
            status, _, location = self.day.post_form(
                f"/batch/{self.batch_id}/assign",
                {"labeler_id": [typed], "overlap_count": "0"},
                referer=f"/batch/{self.batch_id}",
            )
            self.assertEqual(status, 303, typed)
            shown = urllib.parse.unquote_plus(location or "")
            self.assertIn("err=", shown, typed)
            self.assertIn(named, shown, typed)
            self.assertEqual(self.assignment_count(), 0, typed)

    def test_plain_and_arabic_ids_assign(self) -> None:
        status, _, location = self.day.post_form(
            f"/batch/{self.batch_id}/assign",
            {"labeler_id": ["١", " 2\t"], "overlap_count": "1"},
            referer=f"/batch/{self.batch_id}",
        )
        self.assertEqual(status, 303)
        self.assertNotIn("err=", urllib.parse.unquote_plus(location or ""))
        self.assertEqual(self.assignment_count(), 4)

    def test_poisoned_int_field_id_refused_named(self) -> None:
        for typed, named in [("1_0", "1_0"), ("+3", "+3"), ("\x0c3", "U+000C")]:
            status, _, location = self.day.post_form(
                "/labelers/remove",
                {"labeler_id": typed},
                referer="/labelers",
            )
            self.assertEqual(status, 303, typed)
            shown = urllib.parse.unquote_plus(location or "")
            self.assertIn("err=", shown, typed)
            self.assertIn(named, shown, typed)
            self.assertEqual(len(self.store.list_labelers()), 10, typed)
        status, _, location = self.day.post_form(
            "/labelers/remove",
            {"labeler_id": "10"},
            referer="/labelers",
        )
        self.assertEqual(status, 303)
        self.assertNotIn("err=", urllib.parse.unquote_plus(location or ""))
        self.assertEqual(len(self.store.list_labelers()), 9)


if __name__ == "__main__":
    unittest.main()
