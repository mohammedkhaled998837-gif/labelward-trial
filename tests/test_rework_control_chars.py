"""A send-back note or name typed with a control character is refused.

Whitespace-like control characters (VT, FF, NEL) used to vanish in
the strip, so the clean spelling was stored silently; an internal
non-whitespace control character was stored invisibly in the note
the labeler reads and in the report. Both send-back doors -- one
task and the below-bar bulk -- refuse the raw value, naming the
field and the U+XXXX code, and send nothing back. Tab stays
allowed, line breaks stay allowed in the note, and Arabic passes
whole.
"""

import pathlib
import unittest

from labelward.importers import parse_label_studio
from labelward.store import Store, StoreError

FIXTURES = pathlib.Path(__file__).resolve().parent.parent / "fixtures"
LABELS = ["positive", "negative", "neutral"]
NAMES = {"11": "سارة (Sara)", "12": "عمر (Omar)"}


class ReworkControlCharsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)
        content = (FIXTURES / "clean/label-studio-export.json").read_text(
            encoding="utf-8"
        )
        result = parse_label_studio(
            content, LABELS, annotator_map=NAMES, date_field="received_date"
        )
        batch_id, _ = self.store.create_batch_from_import(
            "rework-control-chars", "classification", LABELS, "label_studio", result
        )
        if batch_id is None:
            raise AssertionError("clean import created no batch")
        self.batch_id = batch_id
        labelers = {entry["name"]: entry for entry in self.store.list_labelers()}
        assignments = {
            a["external_id"]: a
            for a in self.store.assignments_for_labeler(labelers["عمر (Omar)"]["id"])
        }
        self.assignment = assignments["5"]
        self.assertEqual(self.assignment["status"], "submitted")

    def request_count(self) -> int:
        row = self.store.db.execute(
            "SELECT COUNT(*) AS n FROM rework_requests"
        ).fetchone()
        return int(row["n"])

    def assignment_status(self) -> str:
        row = self.store.db.execute(
            "SELECT status FROM assignments WHERE id = ?",
            (self.assignment["id"],),
        ).fetchone()
        return str(row["status"])

    def test_note_refuses_control_chars_and_sends_nothing_back(self) -> None:
        cases = [
            ("fix\x0b", "U+000B"),
            ("\x0cfix", "U+000C"),
            ("fix\x85", "U+0085"),
            ("fi\x01x", "U+0001"),
        ]
        for note, code in cases:
            with self.subTest(code=code):
                with self.assertRaises(StoreError) as ctx:
                    self.store.request_rework(self.assignment["id"], note, "QA lead")
                self.assertIn("rework note", str(ctx.exception))
                self.assertIn(code, str(ctx.exception))
                self.assertEqual(self.request_count(), 0)
                self.assertEqual(self.assignment_status(), "submitted")

    def test_name_refuses_control_chars_and_sends_nothing_back(self) -> None:
        cases = [
            ("Lead\x0b", "U+000B"),
            ("\x85Lead", "U+0085"),
            ("Lead\nOne", "U+000A"),
        ]
        for name, code in cases:
            with self.subTest(code=code):
                with self.assertRaises(StoreError) as ctx:
                    self.store.request_rework(self.assignment["id"], "fix this", name)
                self.assertIn("send-back name", str(ctx.exception))
                self.assertIn(code, str(ctx.exception))
                self.assertEqual(self.request_count(), 0)
                self.assertEqual(self.assignment_status(), "submitted")

    def test_bulk_send_back_refuses_poisoned_note_first(self) -> None:
        self.store.set_quality_bar(self.batch_id, 80, "QA lead")
        with self.assertRaises(StoreError) as ctx:
            self.store.send_back_below_bar(self.batch_id, "fix\x0b", "QA lead")
        self.assertIn("rework note", str(ctx.exception))
        self.assertIn("U+000B", str(ctx.exception))
        self.assertEqual(self.request_count(), 0)

    def test_bulk_poisoned_refused_even_with_no_bar_set(self) -> None:
        # The typed value is checked before the bar: with no bar set,
        # a poisoned note or name is refused by name, not hidden
        # behind the no-bar refusal.
        with self.assertRaises(StoreError) as ctx:
            self.store.send_back_below_bar(self.batch_id, "fix\x1b", "QA lead")
        self.assertIn("rework note", str(ctx.exception))
        self.assertIn("U+001B", str(ctx.exception))
        with self.assertRaises(StoreError) as ctx:
            self.store.send_back_below_bar(self.batch_id, "fix", "Lead\x7f")
        self.assertIn("send-back name", str(ctx.exception))
        self.assertIn("U+007F", str(ctx.exception))
        self.assertEqual(self.request_count(), 0)
        self.assertEqual(self.assignment_status(), "submitted")
        with self.assertRaises(StoreError) as ctx:
            self.store.send_back_below_bar(self.batch_id, "fix", "QA lead")
        self.assertIn("no quality bar", str(ctx.exception))
        self.assertEqual(self.request_count(), 0)

    def test_arabic_note_with_tab_and_line_breaks_stored_whole(self) -> None:
        note = "راجع السخرية\tهنا\r\nوالجملة الأخيرة"
        self.store.request_rework(self.assignment["id"], note, "ليلى\tالقائدة")
        self.assertEqual(self.request_count(), 1)
        self.assertEqual(self.assignment_status(), "rework")
        row = self.store.db.execute(
            "SELECT reason, requested_by FROM rework_requests"
        ).fetchone()
        self.assertEqual(row["reason"], note)
        self.assertEqual(row["requested_by"], "ليلى\tالقائدة")

    def test_edit_note_refuses_control_chars_and_keeps_old_note(self) -> None:
        self.store.request_rework(self.assignment["id"], "fix this", "QA lead")
        with self.assertRaises(StoreError) as ctx:
            self.store.edit_rework_note(self.assignment["id"], "fix\x85", "QA lead")
        self.assertIn("rework note", str(ctx.exception))
        self.assertIn("U+0085", str(ctx.exception))
        row = self.store.db.execute("SELECT reason FROM rework_requests").fetchone()
        self.assertEqual(row["reason"], "fix this")
        self.store.edit_rework_note(
            self.assignment["id"], "راجع\nالجملة الأخيرة", "QA lead"
        )
        row = self.store.db.execute("SELECT reason FROM rework_requests").fetchone()
        self.assertEqual(row["reason"], "راجع\nالجملة الأخيرة")


if __name__ == "__main__":
    unittest.main()
