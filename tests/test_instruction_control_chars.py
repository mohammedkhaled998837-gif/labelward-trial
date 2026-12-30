"""Instructions typed with a control character are refused by name.

Whitespace-like control characters (VT, FF, NEL) at either end of
the instruction text, a version reason, or the name of who wrote,
activated, withdrew, attached, or detached the instructions used
to vanish in the strip or canonicalisation, so the clean spelling
was stored silently; an internal one was stored invisibly in the
text labelers work under and the report cites. Every instruction
door refuses the raw value, naming the field and the U+XXXX code,
and saves nothing. Tab stays allowed everywhere, a line break
stays allowed in the long texts (instruction text and reasons)
but not in names, and Arabic passes whole.
"""

import unittest

from labelward.importers import parse_csv
from labelward.store import Store, StoreError

LABELS = ["positive", "negative", "neutral"]
TEXT = "السخرية سلبية\tفي التعليمات\r\nوالجملة الأخيرة حاسمة"
WRITER = "ليلى\tالقائدة"


class InstructionControlCharsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)

    def create_clean(self) -> int:
        iset = self.store.create_instruction_set(
            "support sentiment", LABELS, TEXT, WRITER
        )
        return int(iset["id"])

    def versions(self) -> list[dict[str, object]]:
        sets = self.store.list_instruction_sets()
        if not sets:
            return []
        return [dict(v) for v in sets[0]["versions"]]

    def test_create_refuses_control_chars_and_saves_nothing(self) -> None:
        cases = [
            ("support\x0b", LABELS, TEXT, WRITER, "instruction set name", "U+000B"),
            (
                "support",
                ["positive\x85", "negative"],
                TEXT,
                WRITER,
                "label name",
                "U+0085",
            ),
            (
                "support",
                LABELS,
                "label sarcasm\x0b",
                WRITER,
                "instruction text",
                "U+000B",
            ),
            (
                "support",
                LABELS,
                "\x0clabel sarcasm",
                WRITER,
                "instruction text",
                "U+000C",
            ),
            (
                "support",
                LABELS,
                "label sarcasm\x85",
                WRITER,
                "instruction text",
                "U+0085",
            ),
            (
                "support",
                LABELS,
                "lab\x01el sarcasm",
                WRITER,
                "instruction text",
                "U+0001",
            ),
            (
                "support",
                LABELS,
                TEXT,
                "Lead\x0b",
                "who wrote the instructions",
                "U+000B",
            ),
            (
                "support",
                LABELS,
                TEXT,
                "Lead\nOne",
                "who wrote the instructions",
                "U+000A",
            ),
        ]
        for name, labels, text, writer, field, code in cases:
            with self.subTest(field=field, code=code):
                with self.assertRaises(StoreError) as ctx:
                    self.store.create_instruction_set(name, labels, text, writer)
                self.assertIn(field, str(ctx.exception))
                self.assertIn(code, str(ctx.exception))
                self.assertEqual(self.store.list_instruction_sets(), [])

    def test_clean_arabic_create_and_version_doors(self) -> None:
        set_id = self.create_clean()
        versions = self.versions()
        self.assertEqual(len(versions), 1)
        self.assertEqual(versions[0]["text"], TEXT)
        self.assertEqual(versions[0]["created_by"], WRITER)
        self.assertEqual(versions[0]["status"], "in-force")

        poisoned = [
            ("new text\x0b", "typo", WRITER, "instruction text", "U+000B"),
            ("new text", "typo\x85", WRITER, "instruction version reason", "U+0085"),
            ("new text", "typo", "\x0cLead", "who wrote the instructions", "U+000C"),
        ]
        for text, reason, writer, field, code in poisoned:
            with self.subTest(field=field, code=code):
                with self.assertRaises(StoreError) as ctx:
                    self.store.add_instruction_version(set_id, text, reason, writer)
                self.assertIn(field, str(ctx.exception))
                self.assertIn(code, str(ctx.exception))
                self.assertEqual(len(self.versions()), 1)

        reason = "تصحيح خطأ\tمطبعي\nفي المثال"
        v2 = self.store.add_instruction_version(set_id, "نص جديد كامل", reason, WRITER)
        self.assertEqual(v2["status"], "upcoming")
        self.assertEqual(v2["reason"], reason)
        self.assertEqual(len(self.versions()), 2)

        with self.assertRaises(StoreError) as ctx:
            self.store.activate_instruction_version(v2["id"], "Lead\x0b")
        self.assertIn("who put this version in force", str(ctx.exception))
        self.assertIn("U+000B", str(ctx.exception))
        self.assertEqual(self.versions()[1]["status"], "upcoming")

        activated = self.store.activate_instruction_version(v2["id"], WRITER)
        self.assertEqual(activated["status"], "in-force")
        self.assertEqual(activated["activated_by"], WRITER)

    def test_withdraw_attach_detach_refuse_control_chars(self) -> None:
        set_id = self.create_clean()
        v2 = self.store.add_instruction_version(set_id, "نص ثانٍ", "سبب", WRITER)
        first_id = self.versions()[0]["id"]
        if not isinstance(first_id, int):
            raise AssertionError("version id is not an int")
        v1_id = first_id

        for actor, reason, field, code in [
            ("Lead\x85", "unused", "who withdraws it", "U+0085"),
            (WRITER, "unused\x0b", "withdrawal reason", "U+000B"),
        ]:
            with self.subTest(field=field):
                with self.assertRaises(StoreError) as ctx:
                    self.store.withdraw_instruction_version(v2["id"], actor, reason)
                self.assertIn(field, str(ctx.exception))
                self.assertIn(code, str(ctx.exception))
                self.assertEqual(self.versions()[1]["status"], "upcoming")
        withdrawn = self.store.withdraw_instruction_version(
            v2["id"], WRITER, "نسخة غير مستخدمة\nبسبب واضح"
        )
        self.assertEqual(withdrawn["status"], "withdrawn")

        result = parse_csv("id,text\nT1,one\nT2,two\n", LABELS)
        batch_id, _ = self.store.create_batch_from_import(
            "instruction-control-chars", "classification", LABELS, "csv", result
        )
        if batch_id is None:
            raise AssertionError("clean import created no batch")
        batch = self.store.get_batch(batch_id)
        if batch is None:
            raise AssertionError("batch vanished")

        attach_cases: list[tuple[str, str | None, str, str]] = [
            ("Lead\x0b", None, "who attached the instructions", "U+000B"),
            (WRITER, "attach\x85", "citation correction reason", "U+0085"),
        ]
        for actor3, reason3, field, code in attach_cases:
            with self.subTest(field=field):
                with self.assertRaises(StoreError) as ctx:
                    self.store.attach_instructions(batch_id, v1_id, actor3, reason3)
                self.assertIn(field, str(ctx.exception))
                self.assertIn(code, str(ctx.exception))
                kept = self.store.get_batch(batch_id)
                if kept is None:
                    raise AssertionError("batch vanished")
                self.assertIsNone(kept.get("instruction_version_id"))

        attached = self.store.attach_instructions(batch_id, v1_id, WRITER)
        if attached is None:
            raise AssertionError("clean attach recorded nothing")
        self.assertEqual(attached["version_id"], v1_id)

        for actor2, reason2, field, code in [
            ("\x0cLead", "wrong set", "who detaches it", "U+000C"),
            (WRITER, "wrong\x01set", "detachment reason", "U+0001"),
        ]:
            with self.subTest(field=field):
                with self.assertRaises(StoreError) as ctx:
                    self.store.detach_instructions(batch_id, actor2, reason2)
                self.assertIn(field, str(ctx.exception))
                self.assertIn(code, str(ctx.exception))
                kept = self.store.get_batch(batch_id)
                if kept is None:
                    raise AssertionError("batch vanished")
                self.assertEqual(kept.get("instruction_version_id"), v1_id)

        self.store.detach_instructions(batch_id, WRITER, "مجموعة غلط\nللتجربة")
        kept = self.store.get_batch(batch_id)
        if kept is None:
            raise AssertionError("batch vanished")
        self.assertIsNone(kept.get("instruction_version_id"))


if __name__ == "__main__":
    unittest.main()
