"""Quiz answer field ids and instruction version id read as typed.

Hand expectation: one question, expected "positive". An answer field
named answer_ followed by 5000 zeros then the question id is that
question's answer (leading zeros are padding), so Sara's attempt
scores 1 of 1 = 100.00%. The same field with 5000 nines is refused
by name naming the digit count, never a 500, and no attempt is
saved. Two spellings of one question's answer field with different
answers (answer_<id> and answer_0<id>) are ambiguous, so the whole
attempt is refused and nothing is saved instead of the last one
silently winning. An instruction version_id written as 5000 zeros
then 999999 is the version 999999, which does not exist, so it is
refused by name, never a 500.
"""

import unittest

from tests.http_helper import HttpDay


class QuizAnswerFieldTypedTest(unittest.TestCase):
    def test_padded_answer_field_scores_and_huge_refused(self) -> None:
        day = HttpDay()
        try:
            store = day.store
            sara, _ = store.add_labeler("Sara")
            quiz_id = store.create_quiz("Sentiment", "75", created_by="QA lead")
            store.add_quiz_question(
                quiz_id,
                "A review saying 'not bad' is?",
                "positive",
                created_by="QA lead",
            )
            quiz = store.get_quiz(quiz_id)
            assert quiz is not None
            question_id = int(quiz["questions"][0]["id"])

            status, _page, location = day.post_form(
                f"/quiz/{quiz_id}/attempts",
                {
                    "labeler_id": str(sara["id"]),
                    "recorded_by": "QA lead",
                    "answer_" + "0" * 5000 + str(question_id): "positive",
                },
                referer=f"/quiz/{quiz_id}",
            )
            self.assertEqual(status, 303)
            self.assertNotIn("err=", location or "")
            quiz = store.get_quiz(quiz_id)
            assert quiz is not None
            self.assertEqual(quiz["summary"][0]["attempts"], 1)
            self.assertEqual(quiz["summary"][0]["best_percent"], "100.00")

            status, page, location = day.post_form(
                f"/quiz/{quiz_id}/attempts",
                {
                    "labeler_id": str(sara["id"]),
                    "recorded_by": "QA lead",
                    "answer_" + "9" * 5000: "positive",
                },
                referer=f"/quiz/{quiz_id}",
            )
            self.assertNotEqual(status, 500)
            self.assertIn("5000", (location or "") + page)
            quiz = store.get_quiz(quiz_id)
            assert quiz is not None
            self.assertEqual(quiz["summary"][0]["attempts"], 1)

            status, _page, location = day.post_form(
                f"/quiz/{quiz_id}/attempts",
                {
                    "labeler_id": str(sara["id"]),
                    "recorded_by": "QA lead",
                    f"answer_{question_id}": "positive",
                    f"answer_0{question_id}": "negative",
                },
                referer=f"/quiz/{quiz_id}",
            )
            self.assertNotEqual(status, 500)
            self.assertIn("err=", location or "")
            quiz = store.get_quiz(quiz_id)
            assert quiz is not None
            self.assertEqual(quiz["summary"][0]["attempts"], 1)

            status, _page, _location = day.post_form(
                "/batch/1/instructions",
                {
                    "version_id": "0" * 5000 + "999999",
                    "actor": "QA lead",
                    "reason": "",
                },
                referer="/batch/1",
            )
            self.assertNotEqual(status, 500)
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
