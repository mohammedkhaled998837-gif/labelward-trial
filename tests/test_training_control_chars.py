"""Training session doors read typed text as typed.

Worked example: one batch, 2 tasks, both double-labeled with
disagreement and both adjudicated, so a session for Omar has exactly
2 exercises. Poisoned create/attendance/remove/complete/cancel change
nothing (0 sessions, then total stays 2, status stays open); clean
Arabic with tab creates, removing one unanswered exercise leaves 1,
answering it and completing closes the session. A second session
cancelled with a clean Arabic two-line reason keeps the reason whole.
"""

import unittest

from labelward.importers import parse_csv
from labelward.store import Store, StoreError

LABELS = ["positive", "negative", "neutral"]


class TrainingControlCharsTest(unittest.TestCase):
    store: Store
    omar_id: int
    batch_id: int

    def setUp(self) -> None:
        self.store = Store(":memory:")
        sara, _ = self.store.add_labeler("سارة")
        omar, _ = self.store.add_labeler("عمر")
        self.omar_id = omar["id"]
        result = parse_csv("id,text\n1,رسالة أولى\n2,رسالة ثانية\n", LABELS)
        assert not result["errors"]
        batch_id, _ = self.store.create_batch_from_import(
            "Training batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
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

    def tearDown(self) -> None:
        self.store.close()

    def create(self, name: str, bar: str, creator: str) -> dict[str, object]:
        session = self.store.create_training_session(
            self.omar_id, name, bar, 75, creator, batch_id=self.batch_id
        )
        return dict(session)

    def test_create_refuses_poisoned_and_stores_arabic_whole(self) -> None:
        for name, bar, creator, field, code in [
            ("\x0bتدريب", "حد", "ليلى", "training session name", "U+000B"),
            ("تدريب", "حد\x0c", "ليلى", "training bar name", "U+000C"),
            ("تدريب", "حد", "\x85ليلى", "who set up the training", "U+0085"),
            ("تدريب", "حد", "لي\x01لى", "who set up the training", "U+0001"),
        ]:
            with self.subTest(field=field, code=code):
                with self.assertRaises(StoreError) as caught:
                    self.create(name, bar, creator)
                self.assertIn(field, str(caught.exception))
                self.assertIn(code, str(caught.exception))
        self.assertEqual(self.store.list_training_sessions(), [])
        session = self.create("تدريب\tعمر", "حد\tالعودة", "ليلى\tالقائدة")
        self.assertEqual(session["total"], 2)
        self.assertIn("تدريب", str(session["name"]))

    def test_attendance_remove_complete_refuse_poisoned(self) -> None:
        session = self.create("تدريب عمر", "حد العودة", "ليلى")
        session_id = int(str(session["id"]))
        exercises = session["exercises"]
        assert isinstance(exercises, list)
        with self.assertRaises(StoreError) as caught:
            self.store.mark_training_attendance(session_id, "\x0bليلى")
        self.assertIn("U+000B", str(caught.exception))
        current = self.store.get_training_session(session_id)
        assert current is not None
        self.assertIsNone(current["attended_at"])
        self.store.mark_training_attendance(session_id, "ليلى\tالقائدة")
        first = exercises[0]
        assert isinstance(first, dict)
        for actor, reason, code in [
            ("ليلى", "سبب\x1b", "U+001B"),
            ("ليلى\x7f", "سبب نظيف", "U+007F"),
        ]:
            with self.subTest(code=code):
                with self.assertRaises(StoreError) as caught:
                    self.store.remove_training_exercise(
                        int(str(first["id"])), actor, reason
                    )
                self.assertIn(code, str(caught.exception))
        current = self.store.get_training_session(session_id)
        assert current is not None
        self.assertEqual(current["total"], 2)
        removed = self.store.remove_training_exercise(
            int(str(first["id"])), "ليلى", "مكرر\r\nمن الدفعة"
        )
        self.assertEqual(removed["total"], 1)
        remaining = removed["exercises"][0]
        self.store.answer_training_exercise(remaining["id"], "negative", "عمر")
        with self.assertRaises(StoreError) as caught:
            self.store.complete_training_session(session_id, "ليلى\x0c")
        self.assertIn("U+000C", str(caught.exception))
        current = self.store.get_training_session(session_id)
        assert current is not None
        self.assertEqual(current["status"], "open")
        done = self.store.complete_training_session(session_id, "ليلى")
        self.assertEqual(done["status"], "completed")

    def test_cancel_refuses_poisoned_and_keeps_arabic_reason(self) -> None:
        session = self.create("تدريب ثانٍ", "حد العودة", "ليلى")
        session_id = int(str(session["id"]))
        for actor, reason, code in [
            ("ليلى", "\x1bاتلغى", "U+001B"),
            ("\x85ليلى", "اتلغى", "U+0085"),
            ("ليلى\nالقائدة", "اتلغى", "U+000A"),
        ]:
            with self.subTest(code=code):
                with self.assertRaises(StoreError) as caught:
                    self.store.cancel_training_session(session_id, actor, reason)
                self.assertIn(code, str(caught.exception))
        current = self.store.get_training_session(session_id)
        assert current is not None
        self.assertEqual(current["status"], "open")
        reason = "اتلغى\tلظرف\r\nويتعاد الأسبوع الجاي"
        cancelled = self.store.cancel_training_session(session_id, "ليلى", reason)
        self.assertEqual(cancelled["status"], "cancelled")
        self.assertEqual(cancelled["cancel_reason"], reason)


if __name__ == "__main__":
    unittest.main()
