"""A whole-number training bar prints with two decimals everywhere.

Worked example: one batch, 2 tasks, both double-labeled with
disagreement and both adjudicated, so Omar's session has exactly 2
exercises. A bar set to 75 is the same bar on every surface, so the
training-created event must read ``75.00%``, correcting it to 80 must
read ``75.00% -> ... 80.00%``, and completing the session must read
``80.00%`` -- never a bare ``75%`` or ``80%`` that drops the decimals
the training page, print view and CSV already show.
"""

import re
import unittest

from labelward.importers import parse_csv
from labelward.store import Store

LABELS = ["positive", "negative", "neutral"]


class BarPercentFormat4100Test(unittest.TestCase):
    store: Store
    omar_id: int
    batch_id: int

    def setUp(self) -> None:
        self.store = Store(":memory:")
        sara, _ = self.store.add_labeler("Sara")
        omar, _ = self.store.add_labeler("Omar")
        self.omar_id = omar["id"]
        result = parse_csv("id,text\n1,first message\n2,second message\n", LABELS)
        assert not result["errors"]
        batch_id, _ = self.store.create_batch_from_import(
            "Training batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        self.store.assign_batch(batch_id, [sara["id"], omar["id"]], 2)
        answers = {
            ("1", "Sara"): "positive",
            ("1", "Omar"): "negative",
            ("2", "Sara"): "negative",
            ("2", "Omar"): "positive",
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
                "Layla",
            )

    def tearDown(self) -> None:
        self.store.close()

    def _detail(self, kind: str) -> str:
        rows = self.store.db.execute(
            "SELECT detail FROM events WHERE kind = ? ORDER BY id", (kind,)
        ).fetchall()
        self.assertTrue(rows, kind)
        return str(rows[-1]["detail"])

    def test_whole_number_bar_keeps_two_decimals_in_events(self) -> None:
        session = self.store.create_training_session(
            self.omar_id,
            "Omar training",
            "return bar",
            "75",
            "Layla",
            batch_id=self.batch_id,
        )
        created = self._detail("training-created")
        self.assertIn("75.00%", created)
        self.assertIsNone(re.search(r"(?<![\d.])75%", created), created)

        self.store.correct_training_bar(
            session["id"], "return bar", "80", "clean reason", "Layla"
        )
        corrected = self._detail("training-bar-corrected")
        self.assertIn("75.00%", corrected)
        self.assertIn("80.00%", corrected)
        self.assertIsNone(re.search(r"(?<![\d.])75%", corrected), corrected)
        self.assertIsNone(re.search(r"(?<![\d.])80%", corrected), corrected)

        current = self.store.get_training_session(session["id"])
        assert current is not None
        for exercise in current["exercises"]:
            self.store.answer_training_exercise(
                exercise["id"], exercise["expected_label"], "Omar"
            )
        self.store.mark_training_attendance(session["id"], "Layla")
        self.store.complete_training_session(session["id"], "Layla")
        completed = self._detail("training-completed")
        self.assertIn("80.00%", completed)
        self.assertIsNone(re.search(r"(?<![\d.])80%", completed), completed)


if __name__ == "__main__":
    unittest.main()
