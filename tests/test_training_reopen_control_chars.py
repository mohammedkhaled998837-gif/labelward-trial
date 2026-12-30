"""Training reopen and bar-correction doors read typed text as typed.

Worked example: one batch, 2 tasks, both double-labeled with
disagreement and both adjudicated, so a session for Omar has exactly
2 exercises and a bar of 75. Cancelling it, poisoned reopen attempts
change nothing (status stays cancelled); a clean Arabic reopen opens
it. Poisoned bar corrections leave bar name and percent at the
original; a clean Arabic correction to 80 is stored.
"""

import unittest

from labelward.importers import parse_csv
from labelward.store import Store, StoreError

LABELS = ["positive", "negative", "neutral"]


class TrainingReopenControlCharsTest(unittest.TestCase):
    store: Store
    session_id: int

    def setUp(self) -> None:
        self.store = Store(":memory:")
        sara, _ = self.store.add_labeler("سارة")
        omar, _ = self.store.add_labeler("عمر")
        result = parse_csv("id,text\n1,رسالة أولى\n2,رسالة ثانية\n", LABELS)
        assert not result["errors"]
        batch_id, _ = self.store.create_batch_from_import(
            "Training batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.store.assign_batch(batch_id, [sara["id"], omar["id"]], 2)
        answers = {
            ("1", "سارة"): "positive",
            ("1", "عمر"): "negative",
            ("2", "سارة"): "negative",
            ("2", "عمر"): "positive",
        }
        for labeler in self.store.list_labelers():
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                if assignment["batch_id"] == batch_id:
                    self.store.submit(
                        assignment["id"],
                        [
                            {
                                "label": answers[
                                    (assignment["external_id"], labeler["name"])
                                ],
                                "bbox": None,
                                "coord": None,
                            }
                        ],
                    )
        for item in self.store.list_items(batch_id):
            self.store.adjudicate(
                item["id"],
                [{"label": "negative", "bbox": None, "coord": None}],
                "closing sentence decides",
                "ليلى",
            )
        session = self.store.create_training_session(
            omar["id"], "تدريب عمر", "حد العودة", 75, "ليلى", batch_id=batch_id
        )
        self.assertEqual(session["total"], 2)
        self.session_id = session["id"]

    def tearDown(self) -> None:
        self.store.close()

    def test_reopen_refuses_poisoned_and_stores_arabic_whole(self) -> None:
        self.store.cancel_training_session(self.session_id, "ليلى", "اتلغى لظرف")
        for actor, reason, field, code in [
            ("ليلى", "يتعاد\x0b", "training reopening reason", "U+000B"),
            ("ليلى", "\x0cيتعاد", "training reopening reason", "U+000C"),
            ("\x85ليلى", "يتعاد", "who reopens the training", "U+0085"),
            ("لي\x01لى", "يتعاد", "who reopens the training", "U+0001"),
            ("ليلى\nالقائدة", "يتعاد", "who reopens the training", "U+000A"),
        ]:
            with self.subTest(field=field, code=code):
                with self.assertRaises(StoreError) as caught:
                    self.store.reopen_training_session(self.session_id, actor, reason)
                self.assertIn(field, str(caught.exception))
                self.assertIn(code, str(caught.exception))
        current = self.store.get_training_session(self.session_id)
        assert current is not None
        self.assertEqual(current["status"], "cancelled")
        reopened = self.store.reopen_training_session(
            self.session_id, "ليلى\tالقائدة", "يتعاد\tالأسبوع ده\r\nبعد الإجازة"
        )
        self.assertEqual(reopened["status"], "open")

    def test_bar_correction_refuses_poisoned_and_stores_arabic(self) -> None:
        for bar, reason, actor, field, code in [
            ("حد\x0bجديد", "سبب", "ليلى", "training bar name", "U+000B"),
            ("حد جديد", "سبب\x85", "ليلى", "bar correction reason", "U+0085"),
            ("حد جديد", "سبب", "ليلى\x7f", "who corrects the bar", "U+007F"),
            ("حد\nجديد", "سبب", "ليلى", "training bar name", "U+000A"),
        ]:
            with self.subTest(field=field, code=code):
                with self.assertRaises(StoreError) as caught:
                    self.store.correct_training_bar(
                        self.session_id, bar, 80, reason, actor
                    )
                self.assertIn(field, str(caught.exception))
                self.assertIn(code, str(caught.exception))
        current = self.store.get_training_session(self.session_id)
        assert current is not None
        self.assertEqual(current["bar_name"], "حد العودة")
        self.assertEqual(current["bar_percent"], 75)
        corrected = self.store.correct_training_bar(
            self.session_id,
            "حد\tأعلى",
            80,
            "الحد كان واطي\r\nواتراجع",
            "ليلى\tالقائدة",
        )
        self.assertEqual(corrected["bar_percent"], 80)
        self.assertIn("حد", str(corrected["bar_name"]))


if __name__ == "__main__":
    unittest.main()
