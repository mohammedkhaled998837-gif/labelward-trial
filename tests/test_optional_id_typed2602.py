"""Optional id presence read as typed (training, causes, attach).

Worked example: Sara chose neutral on task 8, adjudicated
negative, so one versionless neutral -> negative error pattern.
A control-only optional id (VT/FF/NEL) is something typed, not an
absent field: training batch_id=VT must refuse U+000B creating 0
sessions (blank creates 1, total 1; the batch id creates one on
that batch), cause instruction_version_id=FF must refuse U+000C
recording no cause (blank records it; clear with VT refuses and
the cause stays; blank clear removes it), and attach
version_id=VT+1 must refuse U+000B leaving the batch versionless
(plain 1 attaches).
"""

import hashlib
import pathlib
import unittest
import urllib.parse

from labelward.importers import parse_label_studio
from tests.http_helper import HttpDay

FIXTURES = pathlib.Path(__file__).resolve().parent.parent / "fixtures"
LABELS = ["positive", "negative", "neutral"]
VT = "\x0b"
FF = "\x0c"
NEL = "\x85"


class OptionalIdTypedTest(unittest.TestCase):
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
            "optional id typed",
            "classification",
            LABELS,
            "label_studio",
            result,
            content_hash=hashlib.sha256(content.encode()).hexdigest(),
        )
        if batch_id is None:
            raise AssertionError("import created no batch")
        self.batch_id = batch_id
        item = self.store.list_items(batch_id)[7]
        self.store.adjudicate(
            item["id"],
            [{"label": "negative", "bbox": None, "coord": None}],
            "Neutral was not negative here.",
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

    def causes(self) -> list[str | None]:
        return [
            p["cause"]
            for p in self.store.error_patterns()["patterns"]
            if p["labeler_id"] == self.sara_id
            and p["chose"] == "neutral"
            and p["final"] == "negative"
        ]

    def test_training_batch_id_control_only_refused(self) -> None:
        fields = {
            "labeler_id": str(self.sara_id),
            "name": "optional batch session",
            "bar_name": "match",
            "bar_percent": "80",
            "created_by": "QA lead",
        }
        for typed, code in (
            (VT, "U+000B"),
            (FF + "1", "U+000C"),
            ("1" + NEL, "U+0085"),
        ):
            with self.subTest(typed=repr(typed)):
                self.refused("/training", {**fields, "batch_id": typed}, code)
                self.assertEqual(self.store.list_training_sessions(), [])
        status, _, _ = self.day.post_form("/training", {**fields, "batch_id": ""})
        self.assertEqual(status, 303)
        sessions = self.store.list_training_sessions()
        self.assertEqual(len(sessions), 1)
        self.assertEqual(sessions[0]["total"], 1)
        status, _, _ = self.day.post_form(
            "/training", {**fields, "batch_id": str(self.batch_id)}
        )
        self.assertEqual(status, 303)
        self.assertEqual(len(self.store.list_training_sessions()), 2)

    def test_cause_version_id_control_only_refused(self) -> None:
        category = self.store.add_cause_category("boundary missed", "QA lead")
        fields = {
            "labeler_id": str(self.sara_id),
            "chose": "neutral",
            "final": "negative",
            "cause_id": str(category["id"]),
            "actor": "QA lead",
        }
        self.refused(
            "/errors/cause", {**fields, "instruction_version_id": FF}, "U+000C"
        )
        self.assertEqual(self.causes(), [None])
        status, _, _ = self.day.post_form(
            "/errors/cause", {**fields, "instruction_version_id": ""}
        )
        self.assertEqual(status, 303)
        self.assertEqual(self.causes(), ["boundary missed"])
        self.refused(
            "/errors/cause/clear",
            {**fields, "instruction_version_id": VT},
            "U+000B",
        )
        self.assertEqual(self.causes(), ["boundary missed"])
        status, _, _ = self.day.post_form(
            "/errors/cause/clear", {**fields, "instruction_version_id": " \t"}
        )
        self.assertEqual(status, 303)
        self.assertEqual(self.causes(), [None])

    def test_attach_version_id_control_refused(self) -> None:
        iset = self.store.create_instruction_set(
            "optional id instructions", LABELS, "Label sentiment.", "QA lead"
        )
        version_id = iset["versions"][0]["id"]
        path = f"/batch/{self.batch_id}/instructions"
        self.refused(
            path,
            {"version_id": VT + str(version_id), "actor": "QA lead"},
            "U+000B",
        )
        batch = self.store.get_batch(self.batch_id)
        self.assertIsNotNone(batch)
        assert batch is not None
        self.assertIsNone(batch["instruction_version_id"])
        status, _, _ = self.day.post_form(
            path, {"version_id": str(version_id), "actor": "QA lead"}
        )
        self.assertEqual(status, 303)
        batch = self.store.get_batch(self.batch_id)
        assert batch is not None
        self.assertEqual(batch["instruction_version_id"], version_id)


if __name__ == "__main__":
    unittest.main()
