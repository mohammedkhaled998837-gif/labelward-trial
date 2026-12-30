"""Median training improvement in percentage points.

Hand-calculated first from the after-report fixture: Omar's session
has 5 exercises, before 3/5 = 60.00%. Three completed sessions
answering 4/5, 3/5 and 2/5 correctly give after 80.00%, 60.00% and
40.00%, so improvements are +20, 0 and -20 points and the median
improvement is 0.00 points. An open session and a cancelled session
answered 5/5 stay outside the median. A fourth completed session
at 5/5 = 100.00% (+40) makes the sorted improvements
-20, 0, +20, +40, whose median is (0 + 20) / 2 = 10.00 points.
With no completed session the median is undefined, never zero.
"""

import csv
import io
import unittest

from tests.http_helper import HttpDay
from tests.test_after_report import OMAR, build


class TrainingMedianImprovementTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.ctx = build(self.store)

    def tearDown(self) -> None:
        self.day.close()

    def _session(self, name: str, correct: int, complete: bool = True) -> int:
        store = self.store
        session = store.create_training_session(
            self.ctx["omar"]["id"], name, "return bar", 75, "QA lead"
        )
        for index, exercise in enumerate(session["exercises"]):
            if index < correct:
                label = exercise["expected_label"]
            else:
                label = next(
                    entry
                    for entry in exercise["label_set"]
                    if entry != exercise["expected_label"]
                )
            store.answer_training_exercise(exercise["id"], label, OMAR)
        if complete:
            store.mark_training_attendance(session["id"], "QA lead")
            store.complete_training_session(session["id"], "QA lead")
        return int(session["id"])

    def test_median_improvement_screen_print_csv(self) -> None:
        day, store = self.day, self.store
        self._session("Drill plus20", 4)
        self._session("Drill zero", 3)
        self._session("Drill minus20", 2)
        store.create_training_session(
            self.ctx["sara"]["id"], "Sara open drill", "bar", 50, "QA lead"
        )
        cancelled = self._session("Cancelled perfect", 5, complete=False)
        store.cancel_training_session(cancelled, "QA lead", "duplicate session")

        status, page = day.get("/training")
        self.assertEqual(status, 200)
        self.assertIn("Median improvement 0.00 points", page)
        self.assertIn("completed sessions only", page)

        status, sheet = day.get("/training/print")
        self.assertEqual(status, 200)
        self.assertIn("Median improvement 0.00 points", sheet)

        status, raw, _ = day.request("GET", "/training.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))
        self.assertEqual(len(rows), 5)
        for row in rows:
            self.assertEqual(row["median_improvement_points"], "0.00")

        self._session("Drill plus40", 5)
        status, page = day.get("/training")
        self.assertEqual(status, 200)
        self.assertIn("Median improvement 10.00 points", page)
        status, raw, _ = day.request("GET", "/training.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))
        for row in rows:
            self.assertEqual(row["median_improvement_points"], "10.00")

    def test_no_completed_session_undefined(self) -> None:
        day = HttpDay()
        try:
            status, page = day.get("/training")
            self.assertEqual(status, 200)
            self.assertIn("Median improvement undefined", page)
            status, sheet = day.get("/training/print")
            self.assertEqual(status, 200)
            self.assertIn("Median improvement undefined", sheet)
        finally:
            day.close()
