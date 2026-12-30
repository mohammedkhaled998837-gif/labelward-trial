"""An adjudication typed with a control character is refused by name.

Whitespace-like control characters (VT, FF, NEL) at either end of
the written reason or the adjudicator's name used to vanish in the
strip, so the clean spelling was stored silently; an internal one
was stored invisibly in the reason that the quality report and the
export carry. The adjudication door (also the delivered-final
correction door) refuses the raw value, naming the field and the
U+XXXX code, and saves nothing. Tab stays allowed in both, a line
break stays allowed in the reason (long text) but not in the
adjudicator's name, and Arabic passes whole.
"""

import unittest
from typing import cast

from labelward.importers import parse_csv
from labelward.store import Store, StoreError

LABELS = ["positive", "negative", "neutral"]
FINAL = [{"label": "negative", "bbox": None, "coord": None}]


class AdjudicationControlCharsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)
        result = parse_csv(
            "id,text,label,annotator\n"
            "T1,one,positive,Sara\n"
            "T1,one,negative,Omar\n"
            "T2,two,positive,Sara\n",
            LABELS,
        )
        batch_id, _ = self.store.create_batch_from_import(
            "adjudication-control-chars", "classification", LABELS, "csv", result
        )
        if batch_id is None:
            raise AssertionError("clean import created no batch")
        self.batch_id = batch_id
        items = {i["external_id"]: i for i in self.store.list_items(batch_id)}
        self.item_id = items["T1"]["id"]

    def adjudication(self) -> dict[str, object] | None:
        return cast(
            "dict[str, object] | None",
            self.store.item_state(self.item_id)["adjudication"],
        )

    def test_reason_refuses_control_chars_and_saves_nothing(self) -> None:
        cases = [
            ("sarcasm\x0b", "U+000B"),
            ("\x0csarcasm", "U+000C"),
            ("sarcasm\x85", "U+0085"),
            ("sar\x01casm", "U+0001"),
        ]
        for reason, code in cases:
            with self.subTest(code=code):
                with self.assertRaises(StoreError) as ctx:
                    self.store.adjudicate(self.item_id, FINAL, reason, "Lead")
                self.assertIn("adjudication reason", str(ctx.exception))
                self.assertIn(code, str(ctx.exception))
                self.assertIsNone(self.adjudication())

    def test_adjudicator_refuses_control_chars_and_saves_nothing(self) -> None:
        cases = [
            ("Lead\x0b", "U+000B"),
            ("\x85Lead", "U+0085"),
            ("Le\x01ad", "U+0001"),
            ("Lead\nOne", "U+000A"),
        ]
        for adjudicator, code in cases:
            with self.subTest(code=code):
                with self.assertRaises(StoreError) as ctx:
                    self.store.adjudicate(
                        self.item_id, FINAL, "sarcasm is negative", adjudicator
                    )
                self.assertIn("adjudicator name", str(ctx.exception))
                self.assertIn(code, str(ctx.exception))
                self.assertIsNone(self.adjudication())

    def test_arabic_reason_two_lines_and_tab_adjudicator_stored(self) -> None:
        reason = "السخرية سلبية\tفي التعليمات\nوالجملة الأخيرة حاسمة"
        self.store.adjudicate(self.item_id, FINAL, reason, "ليلى\tالقائدة")
        adjudication = self.adjudication()
        if adjudication is None:
            raise AssertionError("clean adjudication was not saved")
        self.assertEqual(adjudication["reason"], reason)
        self.assertEqual(adjudication["adjudicator"], "ليلى\tالقائدة")
        self.assertEqual(adjudication["final_label"], "negative")

        # A poisoned re-adjudication is refused and the saved
        # decision stays exactly as it was.
        with self.assertRaises(StoreError) as ctx:
            self.store.adjudicate(self.item_id, FINAL, "changed\x0b", "Lead")
        self.assertIn("U+000B", str(ctx.exception))
        kept = self.adjudication()
        if kept is None:
            raise AssertionError("saved adjudication vanished")
        self.assertEqual(kept["reason"], reason)
        self.assertEqual(kept["adjudicator"], "ليلى\tالقائدة")


if __name__ == "__main__":
    unittest.main()
