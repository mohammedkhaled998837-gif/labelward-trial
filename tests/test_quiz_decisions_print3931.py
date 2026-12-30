"""Printable quiz decisions register sheet and CSV.

Hand-calculated first: before any quiz the register is Decisions 0
named empty, CSV header only. Create quiz "=Guidelines <3931>" by
=Lead <3931>, one question, Sara3931 attempts it (recorded by
=Lead <3931>), Mona3931 withdraws the attempt for "=wrong <3931>
key", Omar3931 restores it for "key fixed" — restoring clears the
withdrawn fields on the attempt row, so without a register the
withdrawal and its reason vanish. The register carries Decisions 4
= created 1 + attempts 1 + withdrawn 1 + restored 1, newest
first: Omar3931, Mona3931, the attempt, the creation.
"""

import csv
import io
import unittest
from typing import cast

from tests.http_helper import HttpDay


class QuizDecisionsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def decide(self) -> int:
        row, _ = self.store.add_labeler("Sara3931")
        quiz_id = self.store.create_quiz(
            "=Guidelines <3931>", "50", created_by="=Lead <3931>"
        )
        question_id = self.store.add_quiz_question(
            quiz_id, "Praise only is?", "positive", created_by="=Lead <3931>"
        )
        attempt_id = self.store.record_quiz_attempt(
            quiz_id,
            int(row["id"]),
            {question_id: "positive"},
            recorded_by="=Lead <3931>",
        )
        self.store.withdraw_quiz_attempt(
            quiz_id, attempt_id, "=wrong <3931> key", "Mona3931"
        )
        self.store.restore_quiz_attempt(quiz_id, attempt_id, "key fixed", "Omar3931")
        return cast(int, quiz_id)

    def test_printable_register_newest_first(self) -> None:
        status, empty = self.day.get("/quiz/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable quiz decisions", empty)
        self.assertIn("Decisions 0", empty)
        self.assertNotIn("<form", empty)
        status, empty_csv = self.day.get("/quiz/decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(empty_csv.strip().splitlines()), 1)

        self.decide()
        status, screen = self.day.get("/quiz")
        self.assertEqual(status, 200)
        self.assertIn("/quiz/decisions/print", screen)
        self.assertIn("/quiz/decisions.csv", screen)

        status, sheet = self.day.get("/quiz/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 4", sheet)
        self.assertIn("created 1", sheet)
        self.assertIn("attempts 1", sheet)
        self.assertIn("withdrawn 1", sheet)
        self.assertIn("restored 1", sheet)
        self.assertIn("key fixed", sheet)
        self.assertIn("=wrong &lt;3931&gt; key", sheet)
        self.assertLess(sheet.index("Omar3931"), sheet.index("Mona3931"))
        self.assertLess(sheet.index("Mona3931"), sheet.index("Sara3931"))
        self.assertNotIn("=Lead <3931>", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by", sheet)

        status, text = self.day.get("/quiz/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(
            rows[0],
            ["decision", "detail", "by", "when", "median_quiz_decisions_per_actor"],
        )
        self.assertEqual([r[4] for r in rows[1:]], ["1.00"] * 4)
        self.assertEqual(len(rows), 5)
        self.assertEqual(
            [r[0] for r in rows[1:]],
            ["restored", "withdrawn", "attempt", "created"],
        )
        self.assertEqual(rows[1][2], "Omar3931")
        self.assertEqual(rows[2][2], "Mona3931")
        self.assertIn("'=wrong <3931> key", rows[2][1])
        self.assertEqual(rows[4][2], "'=Lead <3931>")


if __name__ == "__main__":
    unittest.main()
