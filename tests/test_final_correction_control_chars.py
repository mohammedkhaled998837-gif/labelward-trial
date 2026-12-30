"""Final-correction values are read as typed (README step 10).

Worked example: two tasks, both labelers agree positive on task 1 and
negative on task 2, so finals are positive 1, negative 1. Correcting
task 1 to negative makes negative 2; withdrawing restores positive 1,
negative 1. A poisoned new fact / reason / name changes none of that.
"""

import unittest

from labelward import exporters
from labelward.importers import parse_csv
from labelward.store import Store
from labelward.store_common import StoreError

LABELS = ["positive", "negative", "neutral"]


def ann(label: str) -> list[dict[str, object]]:
    return [{"label": label, "bbox": None, "coord": None}]


class FinalCorrectionControlCharsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        sara, _ = self.store.add_labeler("سارة")
        omar, _ = self.store.add_labeler("عمر")
        result = parse_csv("id,text\n1,رسالة أولى\n2,رسالة ثانية\n", LABELS)
        assert not result["errors"], result["errors"]
        self.batch, _ = self.store.create_batch_from_import(
            "Correction batch", "classification", LABELS, "csv", result
        )
        self.store.assign_batch(self.batch, [sara["id"], omar["id"]], 2)
        answers = {"1": "positive", "2": "negative"}
        for labeler in (sara, omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                self.store.submit(
                    assignment["id"], ann(answers[assignment["external_id"]])
                )
        self.items = {i["external_id"]: i for i in self.store.list_items(self.batch)}
        exporters.make_delivery(self.store, self.batch, "csv", created_by="ليلى")

    def tearDown(self) -> None:
        self.store.close()

    def final_label(self, external_id: str) -> str:
        return str(
            self.store.item_state(self.items[external_id]["id"])["final"]["label"]
        )

    def test_poisoned_correction_values_refused_named_nothing_changes(self) -> None:
        cases = [
            ("\x0bوصل التحويل", "سبب", "ليلى", "new fact", "U+000B"),
            ("وصل التحويل\x0c", "سبب", "ليلى", "new fact", "U+000C"),
            ("وصل\x01التحويل", "سبب", "ليلى", "new fact", "U+0001"),
            ("وصل التحويل", "\x85سبب", "ليلى", "correction reason", "U+0085"),
            ("وصل التحويل", "سبب\x7f", "ليلى", "correction reason", "U+007F"),
            ("وصل التحويل", "سبب", "\x0bليلى", "who corrects", "U+000B"),
            ("وصل التحويل", "سبب", "ليلى\n", "who corrects", "U+000A"),
        ]
        for fact, reason, by, field, code in cases:
            with self.subTest(field=field, code=code):
                with self.assertRaises(StoreError) as caught:
                    exporters.preview_final_correction(
                        self.store,
                        self.items["1"]["id"],
                        ann("negative"),
                        fact,
                        reason,
                        by,
                    )
                self.assertIn(field, str(caught.exception))
                self.assertIn(code, str(caught.exception))
                with self.assertRaises(StoreError):
                    exporters.correct_final(
                        self.store,
                        self.items["1"]["id"],
                        ann("negative"),
                        fact,
                        reason,
                        by,
                    )
        self.assertEqual(self.store.list_final_corrections(self.batch), [])
        self.assertEqual(self.final_label("1"), "positive")
        self.assertEqual(self.final_label("2"), "negative")

    def test_clean_arabic_correction_and_poisoned_withdraw(self) -> None:
        fact = "وصل التحويل فعلًا\tبتاريخ اليوم\r\nوأكّده العميل"
        reason = "القرار القديم قرأ الوعد\r\nمش الوصول"
        correction = exporters.correct_final(
            self.store,
            self.items["1"]["id"],
            ann("negative"),
            fact,
            reason,
            "ليلى\tحسن",
        )
        self.assertEqual(correction["new_fact"], fact)
        self.assertEqual(correction["reason"], reason)
        self.assertEqual(self.final_label("1"), "negative")

        for withdraw_reason, actor, field, code in (
            ("\x0bغلط", "ليلى", "withdraw", "U+000B"),
            ("غلط\x01", "ليلى", "withdraw", "U+0001"),
            ("غلط", "\x85ليلى", "who withdraws", "U+0085"),
            ("غلط", "ليلى\r", "who withdraws", "U+000D"),
        ):
            with self.subTest(field=field, code=code):
                with self.assertRaises(StoreError) as caught:
                    exporters.withdraw_final_correction(
                        self.store, correction["id"], withdraw_reason, actor
                    )
                self.assertIn(field, str(caught.exception))
                self.assertIn(code, str(caught.exception))
        still = self.store.get_final_correction(correction["id"])
        assert still is not None
        self.assertEqual(still["status"], "current")
        self.assertEqual(self.final_label("1"), "negative")

        withdrawn = exporters.withdraw_final_correction(
            self.store, correction["id"], "رجعنا للقرار الأول\tبعد المراجعة", "ليلى"
        )
        self.assertEqual(withdrawn["status"], "withdrawn")
        self.assertEqual(self.final_label("1"), "positive")


if __name__ == "__main__":
    unittest.main()
