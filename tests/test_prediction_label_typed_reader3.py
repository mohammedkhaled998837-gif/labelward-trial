"""Prediction labels are read as written, never invented.

Hand expectation: a prediction whose first choice is the number
123 (or the boolean true) carries no readable label, so the
stored predicted_label is empty -- the program never writes
'123' or 'True' as a label the file never chose, the same rule
_label_list applies to labeler choices. A written 'cat' choice
still reads as 'cat'. Predictions stay set aside either way:
the task imports with no annotations.
"""

import json
import unittest

from labelward.importers import parse_label_studio


def _record(choice: object) -> str:
    return json.dumps(
        [
            {
                "id": 1,
                "data": {"text": "hi"},
                "annotations": [],
                "predictions": [
                    {
                        "model_version": "m1",
                        "score": 0.5,
                        "result": [{"type": "choices", "value": {"choices": [choice]}}],
                    }
                ],
            }
        ]
    )


class PredictionLabelTypedTest(unittest.TestCase):
    def test_number_and_boolean_choices_are_not_labels(self) -> None:
        for choice in (123, True):
            out = parse_label_studio(_record(choice), ["cat", "dog"])
            self.assertEqual(out["errors"], [])
            self.assertEqual(len(out["items"]), 1)
            self.assertEqual(out["items"][0]["annotations"], [])
            self.assertEqual(out["items"][0]["predictions"][0]["predicted_label"], "")

    def test_written_choice_still_reads(self) -> None:
        out = parse_label_studio(_record("cat"), ["cat", "dog"])
        self.assertEqual(out["errors"], [])
        self.assertEqual(out["items"][0]["predictions"][0]["predicted_label"], "cat")


if __name__ == "__main__":
    unittest.main()
