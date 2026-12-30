"""The training bar percent is read as typed.

Worked example: one batch, 2 tasks, both double-labeled with
disagreement and both adjudicated, so a session for Omar has exactly
2 exercises. Bar spellings that are not a plain percent (``8_0``,
``8e1``, ``+80``, a vertical tab or NEL around the digits, ``80%``)
create nothing; Arabic-Indic ``٨٠`` creates the session at bar 80.
Correcting to a poisoned spelling keeps bar 80; correcting to a
plain `` 75.5`` with tab padding sets bar 75.5.
"""

import unittest

from labelward.importers import parse_csv
from labelward.store import Store, StoreError

LABELS = ["positive", "negative", "neutral"]


class TrainingBarPercentTypedTest(unittest.TestCase):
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

    def test_create_refuses_non_plain_percent_and_stores_arabic(self) -> None:
        for typed, named in [
            ("8_0", "8_0"),
            ("8e1", "8e1"),
            ("+80", "+80"),
            ("\x0b80", "U+000B"),
            ("80\x85", "U+0085"),
            ("80%", "80%"),
        ]:
            with self.subTest(typed=repr(typed)):
                with self.assertRaises(StoreError) as caught:
                    self.store.create_training_session(
                        self.omar_id,
                        "تدريب عمر",
                        "حد العودة",
                        typed,
                        "ليلى",
                        batch_id=self.batch_id,
                    )
                self.assertIn("bar percent", str(caught.exception))
                self.assertIn(named, str(caught.exception))
        self.assertEqual(self.store.list_training_sessions(), [])
        session = self.store.create_training_session(
            self.omar_id,
            "تدريب عمر",
            "حد العودة",
            "٨٠",
            "ليلى",
            batch_id=self.batch_id,
        )
        self.assertEqual(session["bar_percent"], 80)
        self.assertEqual(session["total"], 2)

    def test_correct_bar_refuses_non_plain_percent(self) -> None:
        session = self.store.create_training_session(
            self.omar_id,
            "تدريب عمر",
            "حد العودة",
            "80",
            "ليلى",
            batch_id=self.batch_id,
        )
        session_id = session["id"]
        for typed, named in [
            ("7_5", "7_5"),
            ("7.5e1", "7.5e1"),
            ("\x0c75", "U+000C"),
        ]:
            with self.subTest(typed=repr(typed)):
                with self.assertRaises(StoreError) as caught:
                    self.store.correct_training_bar(
                        session_id, "حد العودة", typed, "سبب نظيف", "ليلى"
                    )
                self.assertIn("bar percent", str(caught.exception))
                self.assertIn(named, str(caught.exception))
        current = self.store.get_training_session(session_id)
        assert current is not None
        self.assertEqual(current["bar_percent"], 80)
        corrected = self.store.correct_training_bar(
            session_id, "حد العودة", " 75.5\t", "سبب نظيف", "ليلى"
        )
        self.assertEqual(corrected["bar_percent"], 75.5)


if __name__ == "__main__":
    unittest.main()
