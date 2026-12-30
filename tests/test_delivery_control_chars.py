"""A delivery typed with a control character is refused by name.

Whitespace-like control characters (VT, FF, NEL) at either end of
the delivery note or the deliverer's name used to vanish in the
strip, so the clean spelling was recorded silently; an internal one
was stored invisibly in the note and name the delivery list and the
history carry. The delivery step refuses the raw value, naming the
field and the U+XXXX code, and records nothing -- including on the
already-delivered path, where a newly typed poisoned note must not
be silently ignored. Tab stays allowed in both, a line break stays
allowed in the note (long text) but not in the name, and Arabic
passes whole.
"""

from __future__ import annotations

import pathlib
import unittest
from typing import TYPE_CHECKING

from labelward.exporters import make_delivery
from labelward.importers import parse_label_studio
from labelward.store import Store, StoreError

if TYPE_CHECKING:
    from labelward.export_delivery import DeliveryResult

FIXTURES = pathlib.Path(__file__).resolve().parent.parent / "fixtures"
LABELS = ["positive", "negative", "neutral"]
NAMES = {"11": "سارة", "12": "عمر"}


class DeliveryControlCharsTest(unittest.TestCase):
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
            "delivery-control-chars", "classification", LABELS, "label_studio", result
        )
        if batch_id is None:
            raise AssertionError("clean import made no batch")
        self.batch_id = batch_id

    def deliver(self, note: str, created_by: str = "Lead") -> DeliveryResult:
        return make_delivery(
            self.store,
            self.batch_id,
            "csv",
            exclude_unfinished=True,
            note=note,
            created_by=created_by,
        )

    def test_note_refuses_control_chars_and_records_nothing(self) -> None:
        cases = [
            ("final\x0b", "U+000B"),
            ("\x0cfinal", "U+000C"),
            ("final\x85", "U+0085"),
            ("fin\x01al", "U+0001"),
        ]
        for note, code in cases:
            with self.subTest(code=code):
                with self.assertRaises(StoreError) as ctx:
                    self.deliver(note)
                self.assertIn("delivery note", str(ctx.exception))
                self.assertIn(code, str(ctx.exception))
                self.assertEqual(self.store.list_deliveries(self.batch_id), [])
                self.assertEqual(self.store.list_delivery_versions(self.batch_id), [])

    def test_deliverer_refuses_control_chars_and_records_nothing(self) -> None:
        cases = [
            ("Lead\x0b", "U+000B"),
            ("\x85Lead", "U+0085"),
            ("Le\x01ad", "U+0001"),
            ("Lead\nOne", "U+000A"),
        ]
        for created_by, code in cases:
            with self.subTest(code=code):
                with self.assertRaises(StoreError) as ctx:
                    self.deliver("final", created_by)
                self.assertIn("who delivered this", str(ctx.exception))
                self.assertIn(code, str(ctx.exception))
                self.assertEqual(self.store.list_deliveries(self.batch_id), [])
                self.assertEqual(self.store.list_delivery_versions(self.batch_id), [])

    def test_arabic_note_two_lines_and_tab_name_stored(self) -> None:
        note = "التسليم النهائي\tبعد التحكيم\r\nوالأعداد متطابقة"
        delivery = self.deliver(note, "ليلى\tالقائدة")
        self.assertEqual(delivery["note"], note)
        self.assertEqual(delivery["created_by"], "ليلى\tالقائدة")
        self.assertEqual(len(self.store.list_deliveries(self.batch_id)), 1)

    def test_poisoned_note_not_ignored_when_already_delivered(self) -> None:
        self.deliver("final")
        with self.assertRaises(StoreError) as ctx:
            self.deliver("final\x0b")
        self.assertIn("delivery note", str(ctx.exception))
        self.assertIn("U+000B", str(ctx.exception))
        deliveries = self.store.list_deliveries(self.batch_id)
        self.assertEqual(len(deliveries), 1)
        self.assertEqual(deliveries[0]["note"], "final")

    def test_record_delivery_direct_refuses_control_chars(self) -> None:
        for note, created_by, field in [
            ("final\x85", "Lead", "delivery note"),
            ("final", "Lead\x0c", "who delivered this"),
        ]:
            with self.subTest(field=field):
                with self.assertRaises(StoreError) as ctx:
                    self.store.record_delivery(
                        self.batch_id,
                        "csv",
                        "x.csv",
                        b"id,label\n",
                        0,
                        [],
                        note=note,
                        created_by=created_by,
                    )
                self.assertIn(field, str(ctx.exception))
                self.assertEqual(self.store.list_deliveries(self.batch_id), [])


if __name__ == "__main__":
    unittest.main()
