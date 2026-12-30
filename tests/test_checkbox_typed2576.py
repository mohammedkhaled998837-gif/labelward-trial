"""Typed checkbox confirmations (user day: deliver, issue, training, restore).

Worked example: the clean fixture batch has 12 tasks; after one
adjudication some are final and some unfinished, so excluding
unfinished delivers + excludes = 12, both at least 1. Sara has the
adjudicated disagreement, so a confirmed 0% bar creates 1 session.
A confirmation checkbox sends ``1`` ticked and is absent unticked;
a typed ``0``/``no``/``banana`` is the opposite of confirming and
must refuse naming the field and typed value, saving nothing, on
all four doors. ``1`` confirms; absence stays unticked.
"""

import hashlib
import pathlib
import tempfile
import unittest
import urllib.parse

from labelward.importers import parse_label_studio
from tests.http_helper import HttpDay

FIXTURES = pathlib.Path(__file__).resolve().parent.parent / "fixtures"
LABELS = ["positive", "negative", "neutral"]


class CheckboxTypedTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        content = (FIXTURES / "clean/label-studio-export.json").read_text(
            encoding="utf-8"
        )
        result = parse_label_studio(
            content,
            LABELS,
            annotator_map={"11": "سارة (Sara)", "12": "عمر (Omar)"},
            label_from_name="sentiment",
            date_field="received_date",
        )
        batch_id, _ = self.store.create_batch_from_import(
            "checkbox typed",
            "classification",
            LABELS,
            "label_studio",
            result,
            content_hash=hashlib.sha256(content.encode()).hexdigest(),
        )
        if batch_id is None:
            raise AssertionError("import created no batch")
        self.batch_id = batch_id
        item = self.store.list_items(batch_id)[4]
        self.store.adjudicate(
            item["id"],
            [{"label": "negative", "bbox": None, "coord": None}],
            "A week with no reply is a complaint.",
            "QA lead",
        )
        self.sara_id = {e["name"]: e["id"] for e in self.store.list_labelers()}[
            "سارة (Sara)"
        ]

    def tearDown(self) -> None:
        self.day.close()

    def refused(self, path: str, fields: dict[str, str], named: str) -> None:
        status, body, location = self.day.post_form(path, fields)
        shown = body + urllib.parse.unquote(location or "")
        self.assertIn(named, shown)
        self.assertNotEqual(status, 500)

    def test_deliver_exclude_typed_opposite_refused(self) -> None:
        for typed in ("0", "no", "banana"):
            with self.subTest(typed=typed):
                self.refused(
                    f"/batch/{self.batch_id}/deliver",
                    {
                        "format": "csv",
                        "created_by": "QA lead",
                        "exclude_unfinished": typed,
                    },
                    typed,
                )
                self.assertEqual(self.store.list_deliveries(self.batch_id), [])
        status, _, _ = self.day.post_form(
            f"/batch/{self.batch_id}/deliver",
            {"format": "csv", "created_by": "QA lead", "exclude_unfinished": "1"},
        )
        self.assertEqual(status, 303)
        deliveries = self.store.list_deliveries(self.batch_id)
        self.assertEqual(len(deliveries), 1)
        self.assertGreaterEqual(deliveries[0]["delivered_count"], 1)
        self.assertGreaterEqual(deliveries[0]["excluded_count"], 1)
        self.assertEqual(
            deliveries[0]["delivered_count"] + deliveries[0]["excluded_count"], 12
        )

    def test_issue_no_note_typed_opposite_refused(self) -> None:
        self.store.set_fiscal_start_month(4, actor="QA lead")
        fields = {
            "level": "month",
            "period": "2027-04",
            "issuer": "QA lead",
            "issued_date": "2027-05-01",
            "note": "",
        }
        self.refused("/periods/issue", {**fields, "no_note": "no"}, "no_note")
        self.assertEqual(self.store.list_issued_periods(), [])
        status, _, _ = self.day.post_form("/periods/issue", {**fields, "no_note": "1"})
        self.assertEqual(status, 303)
        self.assertEqual(len(self.store.list_issued_periods()), 1)

    def test_training_zero_bar_typed_opposite_refused(self) -> None:
        fields = {
            "labeler_id": str(self.sara_id),
            "name": "zero bar session",
            "bar_name": "match",
            "bar_percent": "0",
            "created_by": "QA lead",
        }
        self.refused(
            "/training", {**fields, "confirm_zero_bar": "0"}, "confirm_zero_bar"
        )
        self.assertEqual(self.store.list_training_sessions(), [])
        status, _, _ = self.day.post_form(
            "/training", {**fields, "confirm_zero_bar": "1"}
        )
        self.assertEqual(status, 303)
        sessions = self.store.list_training_sessions()
        self.assertEqual(len(sessions), 1)
        self.assertEqual(sessions[0]["total"], 1)

    def test_restore_overwrite_typed_opposite_refused(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            manifest = self.store.create_backup(str(root / "backups"))
            target = root / "target.sqlite3"
            target.write_bytes(b"keep me")
            self.refused(
                "/backup/restore",
                {
                    "backup_path": manifest["backup_path"],
                    "target_path": str(target),
                    "actor": "QA lead",
                    "confirm_overwrite": "no",
                },
                "confirm_overwrite",
            )
            self.assertEqual(target.read_bytes(), b"keep me")


if __name__ == "__main__":
    unittest.main()
