"""Printable training session sheet: same session, clean page, blind.

Hand-calculated first from the after-report fixture: Omar took part
in five adjudicated disagreements (batch E tasks 3-6, batch F task
3). His original labels matched the finals on E3, E4 and F3 only, so
before is 3/5 = 60.00%. Answering four exercises with the final and
one against it gives after 4/5 = 80.00%, meeting his lead-set 75%
bar. The printed sheet and its CSV carry exactly those numbers, each
exercise with his before and re-label answers, and never the final
or expected label (the re-label stays blind). An open session with
no answers prints after undefined, never 0, and bar not judged.
"""

import csv
import io
import unittest

from tests.http_helper import HttpDay
from tests.test_after_report import OMAR, SARA, build


class TrainingPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.ctx = build(self.store)

    def tearDown(self) -> None:
        self.day.close()

    def test_print_sheet_matches_hand_calc_and_stays_blind(self) -> None:
        day, store, ctx = self.day, self.store, self.ctx
        session = store.create_training_session(
            ctx["omar"]["id"], "=Drill <b>3402</b>", "return to production", 75, "ليلى"
        )
        self.assertEqual(session["total"], 5)
        self.assertEqual(
            (session["before_matched"], session["before_compared"]), (3, 5)
        )
        # The session screen links the printable sheet and its CSV.
        status, page = day.get(f"/training/{session['id']}")
        self.assertEqual(status, 200)
        self.assertIn(f"/training/{session['id']}/print", page)
        self.assertIn(f"/training/{session['id']}/print.csv", page)

        exercises = session["exercises"]
        for exercise in exercises[:4]:
            store.answer_training_exercise(
                exercise["id"], exercise["expected_label"], OMAR
            )
        wrong = next(
            label
            for label in exercises[4]["label_set"]
            if label != exercises[4]["expected_label"]
        )
        store.answer_training_exercise(exercises[4]["id"], wrong, OMAR)
        store.mark_training_attendance(session["id"], "ليلى")
        done = store.complete_training_session(session["id"], "ليلى")
        self.assertEqual((done["after_matched"], done["after_answered"]), (4, 5))
        self.assertTrue(done["bar_met"])

        status, sheet = day.get(f"/training/{session['id']}/print")
        self.assertEqual(status, 200)
        self.assertIn("Training sheet", sheet)
        self.assertIn("=Drill &lt;b&gt;3402&lt;/b&gt;", sheet)
        self.assertNotIn("<b>3402</b>", sheet)
        self.assertIn(OMAR, sheet)
        self.assertIn("completed", sheet)
        self.assertIn("3/5", sheet)
        self.assertIn("60.00%", sheet)
        self.assertIn("4/5", sheet)
        self.assertIn("80.00%", sheet)
        self.assertIn("return to production", sheet)
        self.assertIn("75.00%", sheet)
        self.assertIn("bar met", sheet)
        # Blind on paper too: no final/expected label is named.
        self.assertNotIn("expected", sheet.lower())
        self.assertNotIn("final label", sheet.lower())
        for tag in ("<form", "<input", "<button", "<select"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by", sheet)
        self.assertIn("Reviewed by", sheet)

        # Same numbers in the CSV export, formula cell escaped, and
        # still no expected/final column.
        status, raw = day.get(f"/training/{session['id']}/print.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertEqual(len(rows), 5)
        self.assertEqual(rows[0]["status"], "completed")
        self.assertEqual(rows[0]["before_matched"], "3")
        self.assertEqual(rows[0]["before_compared"], "5")
        self.assertEqual(rows[0]["before_percent"], "60.00")
        self.assertEqual(rows[0]["after_matched"], "4")
        self.assertEqual(rows[0]["after_answered"], "5")
        self.assertEqual(rows[0]["after_percent"], "80.00")
        self.assertEqual(rows[0]["bar_met"], "yes")
        self.assertIn("'=Drill", raw)
        self.assertNotIn("expected", raw.lower())

    def test_open_session_undefined_and_unknown(self) -> None:
        day, store, ctx = self.day, self.store, self.ctx
        session = store.create_training_session(
            ctx["sara"]["id"], "Sara open drill", "bar", 50, "ليلى"
        )
        status, sheet = day.get(f"/training/{session['id']}/print")
        self.assertEqual(status, 200)
        self.assertIn("Training sheet", sheet)
        self.assertIn(SARA, sheet)
        self.assertIn("open", sheet)
        self.assertIn("undefined", sheet)
        self.assertIn("bar not judged", sheet)
        self.assertIn("not answered yet", sheet)
        self.assertNotIn("<form", sheet)

        status, _ = day.get("/training/999999/print")
        self.assertEqual(status, 404)
        status, _ = day.get("/training/999999/print.csv")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
