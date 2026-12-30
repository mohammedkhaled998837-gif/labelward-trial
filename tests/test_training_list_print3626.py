"""Printable training sessions list.

Hand-calculated first from the after-report fixture: Omar's session
has 5 exercises, before 3/5 = 60.00%; answering four with the final
and one against it gives after 4/5 = 80.00%, meeting the 75% bar,
then completed. A second session for Sara stays open (after
undefined, bar not judged) and a third is cancelled with a reason,
named but outside the judged counts. List: sessions 3, completed 1,
open 1, cancelled 1, bar met 1. The list print and CSV read the
same list_training_sessions as the screen and stay blind: no final
or expected label is named.
"""

import csv
import io
import unittest

from tests.http_helper import HttpDay
from tests.test_after_report import OMAR, build


class TrainingListPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.ctx = build(self.store)

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_list_same_rows_as_screen_and_csv(self) -> None:
        day, store, ctx = self.day, self.store, self.ctx
        done = store.create_training_session(
            ctx["omar"]["id"], "=Drill <b>3626</b>", "return bar", 75, "QA lead"
        )
        exercises = done["exercises"]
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
        store.mark_training_attendance(done["id"], "QA lead")
        store.complete_training_session(done["id"], "QA lead")
        store.create_training_session(
            ctx["sara"]["id"], "Sara open drill", "bar", 50, "QA lead"
        )
        cancelled = store.create_training_session(
            ctx["omar"]["id"], "<Cancelled> drill", "bar", 50, "QA lead"
        )
        store.cancel_training_session(cancelled["id"], "QA lead", "duplicate <session>")

        status, page = day.get("/training")
        self.assertEqual(status, 200)
        self.assertIn("/training/print", page)
        self.assertIn("/training.csv", page)

        status, sheet = day.get("/training/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable training sessions", sheet)
        for text in (
            "Sessions 3",
            "Completed 1",
            "Open 1",
            "Cancelled 1",
            "Bar met 1",
            "=Drill &lt;b&gt;3626&lt;/b&gt;",
            "3/5",
            "60.00%",
            "4/5",
            "80.00%",
            "bar met",
            "Sara open drill",
            "undefined",
            "bar not judged",
            "&lt;Cancelled&gt; drill",
            "duplicate &lt;session&gt;",
        ):
            self.assertIn(text, sheet)
        self.assertNotIn("<b>3626</b>", sheet)
        self.assertNotIn("expected", sheet.lower())
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by / date", sheet)
        self.assertIn("Reviewed by / date", sheet)

        status, raw, _ = day.request("GET", "/training.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))
        self.assertEqual(len(rows), 3)
        by_name = {row["session"]: row for row in rows}
        self.assertIn("'=Drill <b>3626</b>", by_name)
        done_row = by_name["'=Drill <b>3626</b>"]
        self.assertEqual(done_row["status"], "completed")
        self.assertEqual(done_row["before_matched"], "3")
        self.assertEqual(done_row["before_compared"], "5")
        self.assertEqual(done_row["before_percent"], "60.00")
        self.assertEqual(done_row["after_matched"], "4")
        self.assertEqual(done_row["after_answered"], "5")
        self.assertEqual(done_row["after_percent"], "80.00")
        self.assertEqual(done_row["bar_met"], "yes")
        self.assertEqual(by_name["Sara open drill"]["after_percent"], "undefined")
        self.assertEqual(
            by_name["<Cancelled> drill"]["cancel_reason"], "duplicate <session>"
        )
        self.assertNotIn("expected", raw.decode("utf-8").lower())

    def test_empty_list_named(self) -> None:
        day = HttpDay()
        try:
            status, sheet = day.get("/training/print")
            self.assertEqual(status, 200)
            self.assertIn("Sessions 0", sheet)
            self.assertIn("No training sessions yet.", sheet)
            self.assertNotIn("<form", sheet)
            status, raw, _ = day.request("GET", "/training.csv")
            self.assertEqual(status, 200)
            self.assertEqual(len(raw.decode("utf-8").strip().splitlines()), 1)
        finally:
            day.close()
