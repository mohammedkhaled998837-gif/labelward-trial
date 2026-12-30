"""The training bar verdict is exact, not float-rounded.

Worked example: 2 matched of 3 answered is 200/3 percent =
66.666...%, which is below a bar typed 66.66666666666667, so the
bar is not met. Float rounds both sides to the same number and
called it met. A bar typed 66.66 is below 200/3, so that bar is
met; both readings keep the same counts.
"""

import unittest

from labelward.importers import parse_csv
from labelward.store import Store

LABELS = ["positive", "negative"]


class TrainingBarExactVerdictTest(unittest.TestCase):
    def _session(self, bar_percent: str) -> dict[str, object]:
        store = Store(":memory:")
        sara, _ = store.add_labeler("Sara")
        omar, _ = store.add_labeler("Omar")
        result = parse_csv("id,text\n1,one\n2,two\n3,three\n", LABELS)
        assert not result["errors"]
        batch_id, _ = store.create_batch_from_import(
            "Training batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        store.assign_batch(batch_id, [sara["id"], omar["id"]], 3)
        for labeler in store.list_labelers():
            for assignment in store.assignments_for_labeler(labeler["id"]):
                if assignment["batch_id"] == batch_id:
                    store.submit(
                        assignment["id"],
                        [
                            {
                                "label": (
                                    "positive"
                                    if labeler["name"] == "Sara"
                                    else "negative"
                                ),
                                "bbox": None,
                                "coord": None,
                            }
                        ],
                    )
        for item in store.list_items(batch_id):
            store.adjudicate(
                item["id"],
                [{"label": "positive", "bbox": None, "coord": None}],
                "final is positive",
                "Lead",
            )
        session = store.create_training_session(
            omar["id"], "Round", "exact bar", bar_percent, "Lead"
        )
        # Omar answers 2 of 3 with the expected label, 1 against it.
        for index, exercise in enumerate(session["exercises"]):
            store.answer_training_exercise(
                exercise["id"], "positive" if index < 2 else "negative", "Omar"
            )
        refreshed = store.get_training_session(session["id"])
        assert refreshed is not None
        return dict(refreshed)

    def test_bar_above_two_thirds_is_not_met(self) -> None:
        session = self._session("66.66666666666667")
        self.assertEqual(session["after_matched"], 2)
        self.assertEqual(session["after_answered"], 3)
        self.assertIs(session["bar_met"], False)

    def test_bar_below_two_thirds_is_met(self) -> None:
        session = self._session("66.66")
        self.assertIs(session["bar_met"], True)


if __name__ == "__main__":
    unittest.main()
